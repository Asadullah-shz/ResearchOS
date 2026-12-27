from app.publication_templates import TEMPLATES, get_template


def test_common_academic_profiles_are_versioned_and_have_styles():
    expected = {
        "ieee_conference_v1": ("ieee", "numeric"),
        "acm_article_v1": ("acm", "numeric"),
        "springer_journal_v1": ("springer", "numeric"),
        "elsevier_journal_v1": ("elsevier", "numeric"),
        "apa7_manuscript_v1": ("apa7", "author_year"),
        "vancouver_biomedical_v1": ("vancouver", "numeric"),
        "prisma_2020_v1": ("generic", "numeric"),
        "strobe_v4_v1": ("generic", "numeric"),
    }
    for profile, (style, citation_style) in expected.items():
        item = get_template(profile)
        assert item["version"]
        assert item["style"] == style
        assert item["citation_style"] == citation_style
        assert item["required_sections"]
    assert len(TEMPLATES) >= len(expected)
