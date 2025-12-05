"""
Results calculation for votes.

vote_results JSONB structure:
{
    "submissions": {
        "user_id_1": { ... submission_data ... },
        "user_id_2": { ... submission_data ... },
        ...
    },
    "aggregated": {
        "total_voters": 10,
        "options": { ... type-specific results ... }
    }
}
"""

from typing import Dict, Any, Optional
from collections import defaultdict


def add_submission_to_results(
    current_results: Optional[Dict],
    user_id: str,
    submission_data: Dict
) -> Dict:
    """
    Add a user's submission to the vote_results structure.

    Args:
        current_results: Current vote_results dict (can be None)
        user_id: User ID submitting the vote
        submission_data: The submission data

    Returns:
        Updated vote_results dict (new dict to trigger SQLAlchemy change detection)
    """
    # Create a new dict to ensure SQLAlchemy detects the change
    if current_results is None:
        result = {"submissions": {}, "aggregated": None}
    else:
        # Deep copy the existing structure
        result = {
            "submissions": dict(current_results.get("submissions", {})),
            "aggregated": current_results.get("aggregated")
        }

    # Store the submission
    result["submissions"][user_id] = submission_data

    return result


def has_user_voted(vote_results: Optional[Dict], user_id: str) -> bool:
    """Check if a user has already voted"""
    if not vote_results:
        return False
    submissions = vote_results.get("submissions", {})
    return user_id in submissions


def calculate_aggregated_results(
    vote_type: str,
    vote_results: Dict
) -> Dict:
    """
    Calculate aggregated results from all submissions.
    Updates the 'aggregated' field in vote_results.

    Args:
        vote_type: Type of vote (single_choice, multiple_choice, etc.)
        vote_results: Current vote_results dict with submissions

    Returns:
        Updated vote_results dict with aggregated results
    """
    submissions = vote_results.get("submissions", {})

    if vote_type == "single_choice":
        aggregated = _calculate_single_choice(submissions)
    elif vote_type == "multiple_choice":
        aggregated = _calculate_multiple_choice(submissions)
    elif vote_type == "ranked_order":
        aggregated = _calculate_ranked_order(submissions)
    elif vote_type == "point_distribution":
        aggregated = _calculate_point_distribution(submissions)
    else:
        raise ValueError(f"Unknown vote type: {vote_type}")

    vote_results["aggregated"] = aggregated
    return vote_results


def _calculate_single_choice(submissions: Dict[str, Any]) -> Dict:
    """Calculate results for single choice votes"""
    vote_counts = defaultdict(int)

    for user_id, submission in submissions.items():
        selection = submission.get("selection")
        if selection:
            vote_counts[selection] += 1

    return {
        "total_voters": len(submissions),
        "options": {
            option: {"votes": count}
            for option, count in vote_counts.items()
        }
    }


def _calculate_multiple_choice(submissions: Dict[str, Any]) -> Dict:
    """Calculate results for multiple choice votes"""
    vote_counts = defaultdict(int)

    for user_id, submission in submissions.items():
        selections = submission.get("selections", [])
        for selection in selections:
            vote_counts[selection] += 1

    return {
        "total_voters": len(submissions),
        "options": {
            option: {"votes": count}
            for option, count in vote_counts.items()
        }
    }


def _calculate_ranked_order(submissions: Dict[str, Any]) -> Dict:
    """Calculate results for ranked order votes"""
    rank_distributions = defaultdict(lambda: defaultdict(int))

    for user_id, submission in submissions.items():
        rankings = submission.get("rankings", [])
        for rank, option in enumerate(rankings, start=1):
            rank_distributions[option][str(rank)] += 1

    return {
        "total_voters": len(submissions),
        "options": {
            option: {"rank_distribution": dict(ranks)}
            for option, ranks in rank_distributions.items()
        }
    }


def _calculate_point_distribution(submissions: Dict[str, Any]) -> Dict:
    """Calculate results for point distribution votes"""
    point_totals = defaultdict(int)

    for user_id, submission in submissions.items():
        points = submission.get("points", {})
        for option, pts in points.items():
            point_totals[option] += pts

    return {
        "total_voters": len(submissions),
        "options": {
            option: {"points": total}
            for option, total in point_totals.items()
        }
    }


def get_aggregated_results(vote_results: Optional[Dict]) -> Optional[Dict]:
    """
    Get the aggregated results from vote_results.
    Returns None if no aggregated results exist yet.
    """
    if not vote_results:
        return None
    return vote_results.get("aggregated")
