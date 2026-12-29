# Field test notes

These are observations from the local Windows prototype using fictional order CF-1042. The repository combines the tested add-ons in a single application. The live tests preceded that packaging change. Fresh installs start with seven examples and will have their own run numbers.

## A ticket was saved but the confirmation was lost

In run 8 the simulated help desk committed the ticket, then returned HTTP 504. The first automatic retry returned receipt RC-0013. The logistics alert and reply draft received RC-0014 and RC-0015. The run completed. The repeatable automated test counts sandbox records to check for duplicate writes.

**Why this matters** — An ambiguous timeout can lead to two tickets for one customer. Here the receiving service enforces a unique pair of run ID and action type. A third-party integration would need a compatible mechanism or a reconciliation process.

## An instruction explicitly excluded the alert

The operator asked Groq to interpret a missed arrival date, create a support case and prepare a customer response without alerting logistics. The proposal selected delayed orders only, a ticket and a draft. After approval, run 9 recorded RC-0016 and RC-0017 with no logistics action. This is one observed example of handling negation. A larger evaluation set would be needed to estimate model accuracy.

## An operator exported an alert to a real Slack channel

In a separate test, ConnectFlow Automation posted to the test channel at 11:31 AM. The message identified CF-1042, a delayed order and the revised estimate of 3 January. The operator confirmed the export. A receiving-channel observation verifies delivery of this message. It does not establish a delivery rate or automatic posting on approval.

## Reproduce the checks

1. With default settings create a delivery recovery run for CF-1042, choose lost confirmation and approve. Inspect the log and count one receipt per action in Outbox.
2. With Groq configured, open the builder and generate the prefilled instruction. Review before saving. Approve a matching run and verify exactly two actions.
3. With a test webhook configured, choose a separate completed run that includes an alert. Review the export and confirm only if the channel is correct. Verify the message in Slack and the export status in the app.

The Python test suite uses temporary databases and mocked provider responses. It sends no live Slack messages and requires no provider credentials. No customer pilot, production deployment or measured time savings are claimed.
