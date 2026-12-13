#include <assimp/Importer.hpp>
#include <assimp/Exporter.hpp>
#include <assimp/scene.h>
#include <assimp/postprocess.h>
#include <assimp/quaternion.h>
#include <assimp/matrix4x4.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

struct Stats {
    unsigned meshes = 0;
    unsigned vertices = 0;
    unsigned faces = 0;
    unsigned bones = 0;
    unsigned weights = 0;
    unsigned animations = 0;
    unsigned materials = 0;
    unsigned uvSets = 0;
    unsigned animationKeys = 0;
    unsigned embeddedTextures = 0;
    std::set<std::string> boneNames;
    std::set<std::string> animationNames;
};

static std::string escapeJson(const std::string& value) {
    std::ostringstream out;
    for (unsigned char c : value) {
        switch (c) {
        case '"': out << "\\\""; break;
        case '\\': out << "\\\\"; break;
        case '\n': out << "\\n"; break;
        case '\r': out << "\\r"; break;
        case '\t': out << "\\t"; break;
        default:
            if (c < 0x20) {
                out << "\\u" << std::hex << std::setw(4) << std::setfill('0') << static_cast<int>(c);
            } else {
                out << static_cast<char>(c);
            }
        }
    }
    return out.str();
}

static Stats collectStats(const aiScene* scene) {
    Stats stats;
    if (!scene) return stats;
    stats.meshes = scene->mNumMeshes;
    stats.animations = scene->mNumAnimations;
    stats.materials = scene->mNumMaterials;
    for (unsigned i = 0; i < scene->mNumAnimations; ++i) {
        const aiAnimation* animation = scene->mAnimations[i];
        stats.animationNames.insert(animation->mName.C_Str());
        for (unsigned channel = 0; channel < animation->mNumChannels; ++channel) {
            const aiNodeAnim* track = animation->mChannels[channel];
            stats.animationKeys += track->mNumPositionKeys;
            stats.animationKeys += track->mNumRotationKeys;
            stats.animationKeys += track->mNumScalingKeys;
        }
    }
    for (unsigned i = 0; i < scene->mNumTextures; ++i) {
        if (scene->mTextures[i]) ++stats.embeddedTextures;
    }
    for (unsigned i = 0; i < scene->mNumMeshes; ++i) {
        const aiMesh* mesh = scene->mMeshes[i];
        stats.vertices += mesh->mNumVertices;
        stats.faces += mesh->mNumFaces;
        for (unsigned channel = 0; channel < AI_MAX_NUMBER_OF_TEXTURECOORDS; ++channel) {
            if (mesh->HasTextureCoords(channel)) {
                ++stats.uvSets;
            }
        }
        for (unsigned b = 0; b < mesh->mNumBones; ++b) {
            const aiBone* bone = mesh->mBones[b];
            stats.boneNames.insert(bone->mName.C_Str());
            stats.weights += bone->mNumWeights;
        }
    }
    stats.bones = static_cast<unsigned>(stats.boneNames.size());
    return stats;
}

static bool writeReport(const fs::path& file, const Stats& before, const Stats& after,
                        const std::vector<std::string>& changed, bool verified,
                        const std::string& message) {
    std::ofstream out(file, std::ios::binary);
    if (!out) return false;
    out << "{\n  \"verified\": " << (verified ? "true" : "false")
        << ",\n  \"message\": \"" << escapeJson(message) << "\""
        << ",\n  \"changed_bones\": [";
    for (size_t i = 0; i < changed.size(); ++i) {
        if (i) out << ", ";
        out << "\"" << escapeJson(changed[i]) << "\"";
    }
    auto writeStats = [&out](const char* name, const Stats& s) {
        out << "\""
            << name << "\": {"
            << "\"meshes\": " << s.meshes
            << ", \"vertices\": " << s.vertices
            << ", \"faces\": " << s.faces
            << ", \"bones\": " << s.bones
            << ", \"weights\": " << s.weights
            << ", \"animations\": " << s.animations
            << ", \"animation_keys\": " << s.animationKeys
            << ", \"materials\": " << s.materials
            << ", \"embedded_textures\": " << s.embeddedTextures
            << ", \"uv_sets\": " << s.uvSets
            << ", \"animation_names\": [";
        bool first = true;
        for (const auto& animationName : s.animationNames) {
            if (!first) out << ", ";
            out << "\"" << escapeJson(animationName) << "\"";
            first = false;
        }
        out << "]}";
    };
    out << "],\n  ";
    writeStats("source", before);
    out << ",\n  ";
    writeStats("exported", after);
    out << "\n}\n";
    return static_cast<bool>(out);
}

struct RotationOverride {
    std::string name;
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;
};

static std::vector<RotationOverride> readOverrides(const fs::path& file) {
    std::ifstream in(file);
    if (!in) throw std::runtime_error("No se pudo leer el archivo de modificaciones de huesos.");
    std::vector<RotationOverride> values;
    std::string line;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        std::istringstream row(line);
        RotationOverride value;
        std::string sx, sy, sz;
        if (!std::getline(row, value.name, '\t') ||
            !std::getline(row, sx, '\t') ||
            !std::getline(row, sy, '\t') ||
            !std::getline(row, sz)) {
            throw std::runtime_error("Formato de rotación de hueso no válido.");
        }
        value.x = std::stod(sx);
        value.y = std::stod(sy);
        value.z = std::stod(sz);
        if (value.name.empty() || !std::isfinite(value.x) ||
            !std::isfinite(value.y) || !std::isfinite(value.z)) {
            throw std::runtime_error("Rotación no válida en el archivo de modificaciones.");
        }
        values.push_back(value);
    }
    if (values.empty()) throw std::runtime_error("No hay rotaciones que exportar.");
    return values;
}

static void findNodes(aiNode* node, const std::string& name, std::vector<aiNode*>& found) {
    if (!node) return;
    if (node->mName.C_Str() == name) found.push_back(node);
    for (unsigned i = 0; i < node->mNumChildren; ++i) {
        findNodes(node->mChildren[i], name, found);
    }
}

static aiQuaternion deltaQuaternion(const RotationOverride& value) {
    constexpr double toRadians = 3.14159265358979323846 / 180.0;
    const aiQuaternion qx(aiVector3D(1.0f, 0.0f, 0.0f), static_cast<ai_real>(value.x * toRadians));
    const aiQuaternion qy(aiVector3D(0.0f, 1.0f, 0.0f), static_cast<ai_real>(value.y * toRadians));
    const aiQuaternion qz(aiVector3D(0.0f, 0.0f, 1.0f), static_cast<ai_real>(value.z * toRadians));
    return qz * qy * qx;
}

static void applyRotationToNode(aiNode* node, const aiQuaternion& delta) {
    aiVector3D scaling, position;
    aiQuaternion rotation;
    node->mTransformation.Decompose(scaling, rotation, position);
    rotation = rotation * delta;
    node->mTransformation = aiMatrix4x4(scaling, rotation, position);
}

static void applyRotationToAnimations(aiScene* scene, const std::string& name,
                                      const aiQuaternion& delta) {
    for (unsigned a = 0; a < scene->mNumAnimations; ++a) {
        aiAnimation* animation = scene->mAnimations[a];
        for (unsigned c = 0; c < animation->mNumChannels; ++c) {
            aiNodeAnim* channel = animation->mChannels[c];
            if (channel->mNodeName.C_Str() != name) continue;
            for (unsigned k = 0; k < channel->mNumRotationKeys; ++k) {
                channel->mRotationKeys[k].mValue =
                    channel->mRotationKeys[k].mValue * delta;
            }
        }
    }
}

static void collectGlobalTransforms(
    aiNode* node,
    const aiMatrix4x4& parent,
    std::map<std::string, aiMatrix4x4>& nodeWorld,
    std::map<unsigned, aiMatrix4x4>& meshWorld) {
    if (!node) return;
    const aiMatrix4x4 world = parent * node->mTransformation;
    nodeWorld[node->mName.C_Str()] = world;
    for (unsigned i = 0; i < node->mNumMeshes; ++i) {
        // A mesh can be attached to only one bind-pose node for unambiguous skinning.
        meshWorld.emplace(node->mMeshes[i], world);
    }
    for (unsigned i = 0; i < node->mNumChildren; ++i) {
        collectGlobalTransforms(node->mChildren[i], world, nodeWorld, meshWorld);
    }
}

static void updateBindPoseOffsets(aiScene* scene) {
    std::map<std::string, aiMatrix4x4> nodeWorld;
    std::map<unsigned, aiMatrix4x4> meshWorld;
    collectGlobalTransforms(
        scene->mRootNode, aiMatrix4x4(), nodeWorld, meshWorld);

    for (unsigned meshIndex = 0; meshIndex < scene->mNumMeshes; ++meshIndex) {
        aiMesh* mesh = scene->mMeshes[meshIndex];
        if (!mesh->mNumBones) continue;
        const auto meshIt = meshWorld.find(meshIndex);
        if (meshIt == meshWorld.end()) {
            throw std::runtime_error("No se localizó el nodo de malla para recalcular el bind pose.");
        }
        for (unsigned boneIndex = 0; boneIndex < mesh->mNumBones; ++boneIndex) {
            aiBone* bone = mesh->mBones[boneIndex];
            const auto boneIt = nodeWorld.find(bone->mName.C_Str());
            if (boneIt == nodeWorld.end()) {
                throw std::runtime_error(
                    std::string("No se localizó el nodo de bind pose del hueso: ") +
                    bone->mName.C_Str());
            }
            aiMatrix4x4 inverseBone = boneIt->second;
            inverseBone.Inverse();
            // Assimp's offset matrix maps mesh-local coordinates into bone-local
            // coordinates. Recompute it after moving the bind-pose node so the
            // original skinned surface remains in the same rest position.
            bone->mOffsetMatrix = inverseBone * meshIt->second;
        }
    }
}

static void printUsage() {
    std::cerr
        << "Uso:\n"
        << "  kpl_assimp_bridge convert <origen.glb|gltf|obj> <salida.fbx>\n"
        << "  kpl_assimp_bridge export <origen.fbx> <salida.fbx> <rotaciones.tsv> <reporte.json>\n";
}

static int convertFixtureToFbx(const fs::path& input, const fs::path& output) {
    Assimp::Importer importer;
    const aiScene* scene = importer.ReadFile(input.u8string(), aiProcess_ValidateDataStructure);
    if (!scene || !scene->mRootNode) {
        throw std::runtime_error(std::string("No se pudo leer el modelo de prueba: ") + importer.GetErrorString());
    }
    const Stats sourceStats = collectStats(scene);
    if (!sourceStats.meshes || !sourceStats.bones || !sourceStats.weights || !sourceStats.animations) {
        throw std::runtime_error("El modelo fuente no contiene mallas, huesos, pesos y animaciones.");
    }
    Assimp::Exporter exporter;
    const aiReturn status = exporter.Export(scene, "fbx", output.u8string(), 0);
    if (status != AI_SUCCESS) {
        throw std::runtime_error(std::string("No se pudo generar la muestra FBX: ") + exporter.GetErrorString());
    }
    Assimp::Importer verify;
    const aiScene* converted = verify.ReadFile(output.u8string(), aiProcess_ValidateDataStructure);
    if (!converted || !converted->mRootNode) {
        throw std::runtime_error(std::string("La muestra FBX generada no se pudo reabrir: ") + verify.GetErrorString());
    }
    const Stats convertedStats = collectStats(converted);
    if (!convertedStats.meshes || !convertedStats.bones || !convertedStats.weights || !convertedStats.animations) {
        throw std::runtime_error("La conversión de prueba perdió mallas, huesos, pesos o animaciones.");
    }
    std::cout << "Muestra FBX creada: " << convertedStats.meshes << " mallas, "
              << convertedStats.bones << " huesos, " << convertedStats.weights
              << " pesos, " << convertedStats.animations << " animaciones.\n";
    return 0;
}

int main(int argc, char** argv) {
    try {
        if (argc == 4 && std::string(argv[1]) == "convert") {
            return convertFixtureToFbx(fs::u8path(argv[2]), fs::u8path(argv[3]));
        }
        if (argc != 6 || std::string(argv[1]) != "export") {
            printUsage();
            return 2;
        }
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
    const fs::path input = fs::u8path(argv[2]);
    const fs::path output = fs::u8path(argv[3]);
    const fs::path overridesPath = fs::u8path(argv[4]);
    const fs::path reportPath = fs::u8path(argv[5]);
    try {
        Assimp::Importer importer;
        const aiScene* imported = importer.ReadFile(input.u8string(), aiProcess_ValidateDataStructure);
        if (!imported || !imported->mRootNode) {
            throw std::runtime_error(std::string("No se pudo abrir el FBX: ") + importer.GetErrorString());
        }
        aiScene* scene = importer.GetOrphanedScene();
        if (!scene) throw std::runtime_error("Assimp no pudo transferir la escena para edición.");
        const Stats before = collectStats(scene);
        const auto overrides = readOverrides(overridesPath);
        std::vector<std::string> changed;
        for (const auto& value : overrides) {
            std::vector<aiNode*> matches;
            findNodes(scene->mRootNode, value.name, matches);
            if (matches.empty()) {
                throw std::runtime_error("No existe el nodo/hueso: " + value.name);
            }
            if (matches.size() != 1) {
                throw std::runtime_error("El nombre de hueso no es único: " + value.name);
            }
            const aiQuaternion delta = deltaQuaternion(value);
            applyRotationToNode(matches.front(), delta);
            applyRotationToAnimations(scene, value.name, delta);
            changed.push_back(value.name);
        }

        updateBindPoseOffsets(scene);

        Assimp::Exporter exporter;
        const aiReturn result = exporter.Export(scene, "fbx", output.u8string(), 0);
        if (result != AI_SUCCESS) {
            throw std::runtime_error(std::string("Assimp no pudo exportar FBX: ") + exporter.GetErrorString());
        }

        Assimp::Importer verifier;
        const aiScene* roundTrip = verifier.ReadFile(output.u8string(), aiProcess_ValidateDataStructure);
        if (!roundTrip || !roundTrip->mRootNode) {
            throw std::runtime_error(std::string("El FBX generado no se pudo reabrir: ") + verifier.GetErrorString());
        }
        const Stats after = collectStats(roundTrip);

        bool verified = true;
        std::ostringstream reasons;
        auto requireAtLeast = [&](unsigned actual, unsigned expected, const char* field) {
            if (actual < expected) {
                verified = false;
                reasons << field << " reducido (" << expected << " -> " << actual << "); ";
            }
        };
        requireAtLeast(after.meshes, before.meshes, "mallas");
        requireAtLeast(after.vertices, before.vertices, "vértices");
        requireAtLeast(after.faces, before.faces, "caras");
        requireAtLeast(after.bones, before.bones, "huesos");
        requireAtLeast(after.weights, before.weights, "pesos");
        requireAtLeast(after.animations, before.animations, "animaciones");
        requireAtLeast(after.animationKeys, before.animationKeys, "claves de animación");
        requireAtLeast(after.materials, before.materials, "materiales");
        requireAtLeast(after.embeddedTextures, before.embeddedTextures, "texturas embebidas");
        requireAtLeast(after.uvSets, before.uvSets, "canales UV");
        for (const auto& animationName : before.animationNames) {
            if (after.animationNames.find(animationName) == after.animationNames.end()) {
                verified = false;
                reasons << "animación ausente: " << animationName << "; ";
            }
        }
        for (const auto& bone : before.boneNames) {
            if (after.boneNames.find(bone) == after.boneNames.end()) {
                verified = false;
                reasons << "hueso ausente: " << bone << "; ";
            }
        }
        if (!verified) {
            fs::remove(output);
        }
        const std::string message = verified
            ? "FBX reabierto correctamente; mallas, jerarquía de huesos, pesos, UV y animaciones no disminuyeron."
            : reasons.str();
        if (!writeReport(reportPath, before, after, changed, verified, message)) {
            throw std::runtime_error("No se pudo escribir el informe de verificación.");
        }
        if (!verified) {
            std::cerr << "Verificación FBX fallida: " << message << "\n";
            return 3;
        }
        std::cout << message << "\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
}
