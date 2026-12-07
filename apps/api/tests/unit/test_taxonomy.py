"""The taxonomy enums match docs/product/ticket-taxonomy.md."""

from supportpilot.domain.taxonomy import SUBCATEGORIES, Category, Intent, Sentiment, Subcategory


def test_counts_match_the_taxonomy_document() -> None:
    assert len(Category) == 9
    # docs/product/ticket-taxonomy.md: 9 categories, 28 subcategories, 9 intents.
    assert len(Subcategory) == 28
    assert len(Intent) == 9
    assert [sentiment.value for sentiment in Sentiment] == [
        "positive",
        "neutral",
        "negative",
        "very_negative",
    ]


def test_every_category_has_subcategories() -> None:
    assert set(SUBCATEGORIES) == set(Category)


def test_every_subcategory_belongs_to_exactly_one_category() -> None:
    owners = {
        sub: [cat for cat, subs in SUBCATEGORIES.items() if sub in subs] for sub in Subcategory
    }
    assert all(len(categories) == 1 for categories in owners.values()), owners
