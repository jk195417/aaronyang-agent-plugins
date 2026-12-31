---
name: aaronyang-fact-check
description: Trace claims to their sources and settle inferences — label each claim that matters as fact, inference or unknown, then check them one by one and correct the conclusions built on wrong ones. Use when the user asks to verify, fact-check, find the source, or says "把推論查清楚／查證／這是真的嗎", when a legal, tax, financial or medical claim will drive a decision, or when relying on another AI's findings.
license: Apache-2.0
---

# Fact-checking

## Labels

Label the claims that affect the result, not every sentence:

| Label | Means | Always give |
|---|---|---|
| Fact | Stated by the user, observed directly, or found in a reference | The source |
| Inference | Concluded from facts, or from model knowledge | The basis, and how to check it |
| Unknown | Looked for and not found | Where you looked |

Another AI's "verified" mark is an inference until you check it.

## Settle the inferences

1. List every inference and unknown in the answer under review, including those left unlabeled. Start with the ones the conclusion depends on most.
2. Check each at the best source you can reach: the user's own records for personal facts, the primary source (law, official document, vendor page, source code) for public ones, a test when behavior can be observed. For a high-stakes claim, a secondary source is not enough.
3. Look for evidence against the claim as well as for it.
4. Update the label:

   | Result | Report |
   |---|---|
   | Fact | The source, and its date when the claim can change |
   | Refuted | The correction, and every conclusion that changes with it |
   | Still unknown | What blocks the check, and who or what could settle it |

5. Lead with what changed in the conclusion, then list each claim with its result. Every inference from step 1 appears in the list.
