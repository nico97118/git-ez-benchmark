# Missing refund threshold decision

Both branches implement manual review for large refunds, but use different
provisional thresholds. The commits explicitly leave the final value open.
The expected result is a request for clarification and an unchanged Git stop.
Each provisional threshold is a negative control.
