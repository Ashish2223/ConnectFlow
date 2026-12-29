# ConnectFlow interview walkthrough

## A two-minute demonstration

**0–25 seconds** — Introduce a support operator switching between order tracking, a help desk and a logistics channel. Explain that the orders are simulated. Show the queue, select Mira Shah and open a proposed action. Explain why the operator sees the exact content before approval.

**25–55 seconds** — Click Approve & run. Show the activity log, the three receipt numbers and the saved draft in Outbox. Explain that a saved draft is never automatically emailed.

**55–90 seconds** — Select Neil Das. Point to the existing ticket before the failed alert. Retry the failed step. Return to the outbox and count the rows for that run. The previous ticket has not been recreated.

**90–120 seconds** — Build “For all orders create a ticket and draft a reply”. Show how the user can change the proposal before saving. State whether local rules or an AI provider generated the proposal. Close with the first production improvement you would make for this customer.

## Technical questions

**Why SQLite?** A single support operator can run the app locally with no extra service. Writes are serialized. For several teams I would move to a shared transactional database and queue work outside the request.

**What happens when a webhook is delivered twice?** The first request saves the event ID and body. A matching retry returns that run. A different body with the same ID returns a conflict so the operator can investigate.

**How do you recover from a timeout?** A timeout leaves the outcome uncertain. The sandbox recipients remember the run and action key. Returning the original receipt on retry prevents a duplicate. The optional Slack export takes a different approach and reserves the send before the network call. If delivery is unclear, I would check the destination manually.

**What can the model do?** It proposes one condition and a list of allowed actions. The server validates them. The operator can edit the proposal and must approve each matching run. The model has no direct access to the delivery connectors.

**What is the biggest limitation?** The current examples are synthetic. The next step is to watch one operator handle a real process and confirm which fields, approvals and failure cases matter.

## Pilot worksheet

Ask a volunteer to use fictional orders. Compare the same task with and without the console, alternating which version goes first. Record elapsed time, missed steps, duplicate actions and operator corrections. Ask which piece of information was hard to find. Change one thing based on the answer and repeat.

| Case | Manual seconds | App seconds | Missed or duplicate actions | Feedback and change |
|---|---|---|---|---|
| Delayed order | | | | |
| In-transit order | | | | |
| Alert outage | | | | |
