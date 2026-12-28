# Specs: show every decision

A spec or design document has a **Decisions** section, whichever skill writes it. Each choice that shapes the design gets a
numbered entry (`D1`, `D2`, …) with:

- **The options** that were realistic, in a table with the pros and cons of each. Give the chosen option's real cons too.
- **The choice**, marked in the table: _selected_ (the user decided), _recommended_ (needs the user's answer) or _proposed_
  (you chose it while writing; it stands unless the user objects). Never present your own choice as the user's.
- **Why** that option won, in a sentence or two. If the user gave no reason, say the reasoning is yours.

Put decisions that need an answer first, and start the section with an index table (number, decision, status, choice).
Don't bury a choice in the design text or invent weak options to fill a table. When a decision changes, update its entry and
the design text together.
