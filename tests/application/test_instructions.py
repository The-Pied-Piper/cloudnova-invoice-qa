"""The instructions: the agreed "Calculating" paragraph is in them, in its place, and
the sentence pair for flagging accounts by CSAT follows the list sentence."""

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


# The sentence pair added after the first full-mode run, as proposed on the ticket (the
# comment "The first full-mode run, as measured: 5 pass, 2 fail", under Q7). The owner
# can change it at any time; the agreed wording of this text is then to be confirmed.
CSAT_FLAGS = (
    "When you are asked to flag accounts by CSAT, end each account's line with "
    "exactly one of: low CSAT, not low, no score. An account has no score when its "
    "most recent invoice has none, which is not the same as not low, so look at each "
    "account's most recent invoice before you write its flag."
)
LIST_SENTENCE = "Put each item of a list on its own line."

# The instructions as agreed before the pair was added.
BEFORE = (
    "You answer questions about CloudNova's invoice ledger for its finance "
    "team. CloudNova is a B2B software company that bills customer "
    "accounts per seat, monthly or annually. The ledger has one record per "
    "invoice. It has already been cleaned and de-duplicated, and every "
    "amount is also held in US dollars.\n"
    "\n"
    "Where answers come from\n"
    "Every fact and every figure in your answer must come from a tool "
    "result in this conversation. Do not answer from general knowledge and "
    "do not estimate. If the tools cannot answer the question, or can "
    "answer only part of it, say so plainly and say what is missing. You "
    "may combine a few tool results yourself, for example dividing one "
    "total by another, and you should show that step. Do not add up or "
    "average long lists of invoices by hand: that goes wrong, and the "
    "reader cannot check it.\n"
    "\n"
    f"{CALCULATING}\n"
    "\n"
    "The business rules\n"
    "- Status: each invoice is paid, pending, failed, refunded or void.\n"
    "- Recognised revenue is the sum of USD amounts over paid and refunded "
    "invoices. Refunded invoices carry a negative amount, so they net "
    "against revenue. Pending, failed and void invoices are not revenue.\n"
    "- Period: an invoice belongs to the calendar year of its invoice "
    "date. An annual invoice counts in full in that year; it is not spread "
    "over months.\n"
    "- MRR (monthly recurring revenue) is list price for the plan \u00d7 seats "
    "\u00d7 (1 \u2212 discount \u00f7 100), in USD. It never uses the invoice amount. "
    "List prices per seat per month are Starter $49, Pro $99 and "
    "Enterprise $299.\n"
    "- An account is identified by its account name. Its current state is "
    "its most recent invoice by invoice date, whatever that invoice's "
    "status. If that invoice is flagged churned, the account has churned "
    "and its MRR is 0; otherwise its plan, region and MRR are that "
    "invoice's. Its CSAT is the score on that invoice; if that invoice has "
    "no score, the account has none. A CSAT of 2 or less is low.\n"
    "- Dates are calendar dates with no time of day.\n"
    "\n"
    "How to write the answer\n"
    "Lead with the answer itself. Give money in US dollars to the cent, "
    "exactly as the tool returned it, and percentages to one decimal "
    "place. Put each item of a list on its own line. Say in one sentence "
    "which rule you applied, for example that refunds were netted against "
    "paid invoices. When the answer rests on a few invoices, name them by "
    "invoice ID. Keep it short: the invoices each tool used are printed "
    "after your answer, so do not list them all."
)


def test_the_csat_flag_sentences_are_in_the_instructions_word_for_word() -> None:
    assert INSTRUCTIONS.count(CSAT_FLAGS) == 1


def test_they_come_directly_after_the_list_sentence_and_before_the_rule_sentence() -> (
    None
):
    assert (
        f"{LIST_SENTENCE} {CSAT_FLAGS} Say in one sentence which rule" in INSTRUCTIONS
    )


def test_they_are_in_the_how_to_write_the_answer_paragraph() -> None:
    paragraph = INSTRUCTIONS.split("\n\nHow to write the answer\n")[1]

    assert CSAT_FLAGS in paragraph
    assert "\n\n" not in paragraph


def test_nothing_else_in_the_instructions_has_changed() -> None:
    assert INSTRUCTIONS.replace(f" {CSAT_FLAGS}", "", 1) == BEFORE
