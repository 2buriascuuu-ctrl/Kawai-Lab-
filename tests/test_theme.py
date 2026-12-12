from kawaii_physics_lab.theme import APP_QSS

def test_theme_contains_brand_palette():
    for token in ("#17121b", "#302236", "#d66bba", "#713b70"):
        assert token in APP_QSS.lower()
