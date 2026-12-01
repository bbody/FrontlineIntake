"""Deterministic evaluation of DSM diagnostic rules (from Intake.ipynb)."""

CRITERION_LOGICAL_STATES = {
    "supported": "supported",
    "temporally_unconfirmed": "unresolved",
    "partially_supported": "unresolved",
    "unsupported": "unresolved",
    "contradictory": "contradictory",
    "missing": "unresolved",
}


def evaluate_rules_detailed(
    rules: dict,
    criterion_results: dict[str, str],
) -> dict:

    evaluated_rules = {}

    def combine_statuses(statuses, required):

        supported = statuses.count("supported")
        unresolved = statuses.count("unresolved")

        if supported >= required:
            return "supported"

        if supported + unresolved < required:
            return "contradictory"

        return "unresolved"

    def unique(items):
        results = []

        for item in items:
            if item not in results:
                results.append(item)

        return results

    def evaluate(rule, rule_id):

        # Individual criterion or named rule reference
        if isinstance(rule, str):

            if rule in criterion_results:
                return {
                    "assessment": criterion_results[rule],
                    "criterion_ids": [rule],
                    "unresolved_requirements": [],
                    "checks": [],
                }

            if rule in rules:
                return evaluate_named_rule(rule)

            raise ValueError(
                f"Unknown criterion or rule: {rule}"
            )

        # Temporal relationships and additional qualifications
        if "within_period" in rule:

            requirement = rule["within_period"]

            result = evaluate(
                requirement["rule"],
                rule_id,
            )

            unresolved_requirements = [{
                "rule_id": rule_id,
                "type": "temporal",
                "description": (
                    f"Shared {requirement['duration']}-"
                    f"{requirement['unit']} symptom period"
                ),
                "duration": requirement["duration"],
                "unit": requirement["unit"],
                "criterion_ids": result["criterion_ids"],
            }]

            for qualification in requirement.get(
                "qualifications", []
            ):
                unresolved_requirements.append({
                    "rule_id": rule_id,
                    "type": "qualification",
                    "description": qualification,
                    "criterion_ids": result["criterion_ids"],
                })

            return {
                **result,
                "assessment": combine_statuses(
                    [result["assessment"], "unresolved"],
                    required=2,
                ),
                "unresolved_requirements": unique(
                    result["unresolved_requirements"]
                    + unresolved_requirements
                ),
            }

        # Negation
        if "not" in rule:

            result = evaluate(rule["not"], rule_id)

            return {
                **result,
                "assessment": {
                    "supported": "contradictory",
                    "contradictory": "supported",
                    "unresolved": "unresolved",
                }[result["assessment"]],
            }

        # Determine logical requirements
        if "all_of" in rule:

            operator = "all_of"
            requirements = rule["all_of"]
            required = len(requirements)

        elif "any_of" in rule:

            operator = "any_of"
            requirements = rule["any_of"]
            required = 1

        elif "at_least" in rule:

            operator = "at_least"
            requirements = rule["at_least"]["criteria"]
            required = rule["at_least"]["count"]

        else:
            raise ValueError(f"Unknown rule: {rule}")

        results = [
            evaluate(requirement, rule_id)
            for requirement in requirements
        ]

        statuses = [
            result["assessment"]
            for result in results
        ]

        assessment = combine_statuses(statuses, required)

        criterion_ids = unique([
            criterion_id
            for result in results
            for criterion_id in result["criterion_ids"]
        ])

        unresolved_requirements = unique([
            requirement
            for result in results
            for requirement in result["unresolved_requirements"]
        ])

        checks = unique([
            check
            for result in results
            for check in result["checks"]
        ])

        checks.append({
            "rule_id": rule_id,
            "operator": operator,
            "required": required,
            "total": len(requirements),
            "supported": statuses.count("supported"),
            "unresolved": statuses.count("unresolved"),
            "contradictory": statuses.count("contradictory"),
            "assessment": assessment,
            "criterion_ids": criterion_ids,
        })

        return {
            "assessment": assessment,
            "criterion_ids": criterion_ids,
            "unresolved_requirements": unresolved_requirements,
            "checks": checks,
        }

    def evaluate_named_rule(rule_id):

        if rule_id not in evaluated_rules:

            evaluated_rules[rule_id] = evaluate(
                rules[rule_id]["rule"],
                rule_id,
            )

        return evaluated_rules[rule_id]

    # Construct the evaluated rule summaries
    results = {}

    for rule_id, definition in rules.items():

        result = evaluate_named_rule(rule_id)
        criterion_ids = result["criterion_ids"]

        results[rule_id] = {
            "name": definition["name"],
            "assessment": result["assessment"],

            "satisfied_criteria": [
                criterion_id
                for criterion_id in criterion_ids
                if criterion_results[criterion_id] == "supported"
            ],

            "unresolved_criteria": [
                criterion_id
                for criterion_id in criterion_ids
                if criterion_results[criterion_id] == "unresolved"
            ],

            "contradictory_criteria": [
                criterion_id
                for criterion_id in criterion_ids
                if criterion_results[criterion_id] == "contradictory"
            ],

            "checks": result["checks"],

            "unresolved_requirements": (
                result["unresolved_requirements"]
            ),
        }

    return results
