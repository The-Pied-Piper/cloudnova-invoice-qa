"""The instructions: the agreed "Calculating" paragraph is in them, in its place."""

from cloudnova.application.instructions import INSTRUCTIONS

# The agreed text, from the owner-approved draft on the ticket (the comment "Draft for
# the owner's edits: the calculation tools' descriptions and the addition to the
# instructions"; the owner replied "lgtm").
CALCULATING = (
    "Calculating\n"
    "For any total, count or average, use the sum, count and average tools. They run "
    "in code over every matching record, so their figures are exact; search returns "
    "only a sample and must not be used to calculate. Choose the field that carries "
    "the rule you need: recognised_usd for recognised revenue; amount_usd when the "
    "question is about amounts whatever their status, such as refunds or money stuck "
    "in pending or failed invoices; mrr_usd over accounts for MRR, where a churned "
    "account counts as 0. No tool takes another tool's result. For a rate, or a "
    "figure per account, make the separate calls and divide yourself, and show the "
    "division. The share that count returns is of all records of that kind, not of "
    "one group."
)


def test_the_instructions_are_a_non_blank_text() -> None:
    assert isinstance(INSTRUCTIONS, str)
    assert INSTRUCTIONS.strip()


def test_the_calculating_paragraph_is_in_the_instructions_word_for_word() -> None:
    assert CALCULATING in INSTRUCTIONS


def test_it_comes_after_where_answers_come_from_and_before_the_business_rules() -> None:
    assert f"\n\n{CALCULATING}\n\nThe business rules\n" in INSTRUCTIONS
    assert INSTRUCTIONS.index("Where answers come from\n") < INSTRUCTIONS.index(
        CALCULATING
    )
    assert INSTRUCTIONS.count("Calculating\n") == 1
