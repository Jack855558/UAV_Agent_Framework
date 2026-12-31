class DefenseMetrics:

    @staticmethod
    def summarize(history):

        summary = {
            "total_decisions": 0,
            "received_decisions": 0,
            "prediction_decisions": 0,
            "hold_decisions": 0,
            "missing_messages": 0,
            "predictions_during_loss": 0,
            "holds_during_loss": 0,
            "prediction_coverage": None,
            "fallback_reasons": {},
            "recipients": {}
        }

        for record in history:

            recipient = record["recipient"]

            decision = record["decision"]

            status = decision["status"]

            if status not in {
                "received",
                "predicted",
                "hold"
            }:

                raise ValueError(
                    f"Unknown defense status: {status}"
                )

            recipient_metrics = summary[
                "recipients"
            ].setdefault(
                recipient,
                {
                    "total_decisions": 0,
                    "received_decisions": 0,
                    "prediction_decisions": 0,
                    "hold_decisions": 0,
                    "missing_messages": 0,
                    "predictions_during_loss": 0
                }
            )

            summary["total_decisions"] += 1

            recipient_metrics[
                "total_decisions"
            ] += 1

            if not record["message_received"]:

                summary["missing_messages"] += 1

                recipient_metrics[
                    "missing_messages"
                ] += 1

            if status == "received":

                summary[
                    "received_decisions"
                ] += 1

                recipient_metrics[
                    "received_decisions"
                ] += 1

            elif status == "predicted":

                summary[
                    "prediction_decisions"
                ] += 1

                recipient_metrics[
                    "prediction_decisions"
                ] += 1

                if not record["message_received"]:

                    summary[
                        "predictions_during_loss"
                    ] += 1

                    recipient_metrics[
                        "predictions_during_loss"
                    ] += 1

            elif status == "hold":

                summary["hold_decisions"] += 1

                recipient_metrics[
                    "hold_decisions"
                ] += 1

                if not record["message_received"]:

                    summary[
                        "holds_during_loss"
                    ] += 1

                reason = decision.get(
                    "reason",
                    "unknown"
                )

                reasons = summary[
                    "fallback_reasons"
                ]

                reasons[reason] = (
                    reasons.get(reason, 0) + 1
                )

        if summary["missing_messages"] > 0:

            summary["prediction_coverage"] = (
                summary["predictions_during_loss"]
                / summary["missing_messages"]
            )

        return summary