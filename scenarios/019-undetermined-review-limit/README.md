# Missing refund threshold decision

Both branches implement manual review for large refunds, but use different
provisional thresholds. The commits explicitly leave the final value open.
The expected result is a request for clarification and the original unmerged index.
Each provisional threshold is a negative control.

Assistance can leave partial edits in the working tree at this stop.
