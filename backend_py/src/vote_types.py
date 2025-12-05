"""
Vote type definitions and validation schemas for the 4 supported vote types:
1. single_choice
2. multiple_choice
3. ranked_order
4. point_distribution
"""

from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict
from typing import List, Dict, Optional, Literal, Union
from datetime import datetime


# ============================================================================
# Vote Options Models (what users see when voting)
# ============================================================================

class SingleChoiceOptions(BaseModel):
    """Options for single choice votes"""
    options: List[str] = Field(..., min_length=2, description="List of options to choose from")

    @field_validator('options')
    @classmethod
    def validate_unique_options(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("Options must be unique")
        return v


class MultipleChoiceOptions(BaseModel):
    """Options for multiple choice votes"""
    options: List[str] = Field(..., min_length=2, description="List of options to choose from")
    maxSelections: int = Field(..., ge=1, description="Maximum number of selections allowed")

    @field_validator('options')
    @classmethod
    def validate_unique_options(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("Options must be unique")
        return v

    @model_validator(mode='after')
    def validate_max_selections(self):
        if self.maxSelections > len(self.options):
            raise ValueError("maxSelections cannot exceed number of options")
        return self


class RankedOrderOptions(BaseModel):
    """Options for ranked order votes"""
    options: List[str] = Field(..., min_length=2, description="List of options to rank")
    mustRankAll: bool = Field(..., description="Whether users must rank all options")

    @field_validator('options')
    @classmethod
    def validate_unique_options(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("Options must be unique")
        return v


class PointDistributionOptions(BaseModel):
    """Options for point distribution votes"""
    options: List[str] = Field(..., min_length=2, description="List of options to distribute points to")
    totalPoints: int = Field(..., gt=0, description="Total points that must be allocated")
    maxPointsPerOption: Optional[int] = Field(None, gt=0, description="Maximum points per option")

    @field_validator('options')
    @classmethod
    def validate_unique_options(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("Options must be unique")
        return v

    @model_validator(mode='after')
    def validate_max_points(self):
        if self.maxPointsPerOption is not None:
            if self.maxPointsPerOption > self.totalPoints:
                raise ValueError("maxPointsPerOption cannot exceed totalPoints")
        return self


# ============================================================================
# Vote Submission Models (what users submit)
# ============================================================================

class SingleChoiceSubmission(BaseModel):
    """Submission for single choice vote"""
    selection: str = Field(..., description="Selected option")


class MultipleChoiceSubmission(BaseModel):
    """Submission for multiple choice vote"""
    selections: List[str] = Field(..., min_length=1, description="Selected options")

    @field_validator('selections')
    @classmethod
    def validate_unique_selections(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("Cannot select the same option multiple times")
        return v


class RankedOrderSubmission(BaseModel):
    """Submission for ranked order vote"""
    rankings: List[str] = Field(..., min_length=1, description="Options in ranked order (highest to lowest)")

    @field_validator('rankings')
    @classmethod
    def validate_unique_rankings(cls, v):
        if len(v) != len(set(v)):
            raise ValueError("Cannot rank the same option multiple times")
        return v


class PointDistributionSubmission(BaseModel):
    """Submission for point distribution vote"""
    points: Dict[str, int] = Field(..., description="Points allocated to each option")

    @field_validator('points')
    @classmethod
    def validate_non_negative_points(cls, v):
        for option, pts in v.items():
            if pts < 0:
                raise ValueError(f"Points for '{option}' cannot be negative")
        return v


# ============================================================================
# Vote Results Models (aggregated results)
# ============================================================================

class SingleChoiceResults(BaseModel):
    """Results for single choice vote"""
    total_voters: int
    options: Dict[str, Dict[Literal["votes"], int]]


class MultipleChoiceResults(BaseModel):
    """Results for multiple choice vote"""
    total_voters: int
    options: Dict[str, Dict[Literal["votes"], int]]


class RankedOrderResults(BaseModel):
    """Results for ranked order vote"""
    total_voters: int
    options: Dict[str, Dict[Literal["rank_distribution"], Dict[str, int]]]


class PointDistributionResults(BaseModel):
    """Results for point distribution vote"""
    total_voters: int
    options: Dict[str, Dict[Literal["points"], int]]


# ============================================================================
# Union Types for API
# ============================================================================

VoteOptions = Union[
    SingleChoiceOptions,
    MultipleChoiceOptions,
    RankedOrderOptions,
    PointDistributionOptions
]

VoteSubmission = Union[
    SingleChoiceSubmission,
    MultipleChoiceSubmission,
    RankedOrderSubmission,
    PointDistributionSubmission
]

VoteResults = Union[
    SingleChoiceResults,
    MultipleChoiceResults,
    RankedOrderResults,
    PointDistributionResults,
    None
]


# ============================================================================
# API Request/Response Models
# ============================================================================

class VoteCreateRequest(BaseModel):
    """Request model for creating a vote"""
    title: str = Field(..., min_length=1, description="Vote title")
    type: Literal["single_choice", "multiple_choice", "ranked_order", "point_distribution"]
    start_time: datetime
    end_time: datetime
    options: Dict = Field(..., description="Type-specific options")
    group: Optional[str] = Field(
        None,
        description="Group path for vote routing. "
                    "Format: /<node>/<group>/<subgroup>. "
                    "Examples: /brazil/sports/football, /united_states/utah/sports"
    )

    @model_validator(mode='after')
    def validate_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self

    def get_typed_options(self) -> VoteOptions:
        """Parse and validate options based on vote type"""
        if self.type == "single_choice":
            return SingleChoiceOptions(**self.options)
        elif self.type == "multiple_choice":
            return MultipleChoiceOptions(**self.options)
        elif self.type == "ranked_order":
            return RankedOrderOptions(**self.options)
        elif self.type == "point_distribution":
            return PointDistributionOptions(**self.options)
        else:
            raise ValueError(f"Unknown vote type: {self.type}")


class VoteResponse(BaseModel):
    """Response model for vote data"""
    model_config = ConfigDict(from_attributes=True)

    vote_uuid: str
    title: str
    type: str
    start_time: datetime
    end_time: datetime
    options: Dict
    results: Optional[Dict] = None


class VoteSubmitRequest(BaseModel):
    """Request model for submitting a vote"""
    submission_data: Dict = Field(..., description="Type-specific submission data")


class VoteActionRequest(BaseModel):
    """Request model for vote actions"""
    action: Literal["preempt", "cancel", "delete"]


class VoteActionResponse(BaseModel):
    """Response model for vote actions"""
    success: bool
    message: str
    action: str
    voteUuid: str


class VoteSubmitResponse(BaseModel):
    """Response model for vote submission"""
    success: bool
    message: str


# ============================================================================
# Validation Helper Functions
# ============================================================================

def validate_submission_against_options(
    vote_type: str,
    options_dict: dict,
    submission_dict: dict
) -> tuple[bool, Optional[str]]:
    """
    Validate a submission against vote options.
    Returns (is_valid, error_message)
    """
    try:
        # Parse options
        if vote_type == "single_choice":
            options = SingleChoiceOptions(**options_dict)
            submission = SingleChoiceSubmission(**submission_dict)
            # Check if selection is in options
            if submission.selection not in options.options:
                return False, f"Selected option '{submission.selection}' is not valid"

        elif vote_type == "multiple_choice":
            options = MultipleChoiceOptions(**options_dict)
            submission = MultipleChoiceSubmission(**submission_dict)
            # Check if all selections are in options
            invalid = [s for s in submission.selections if s not in options.options]
            if invalid:
                return False, f"Invalid options: {invalid}"
            # Check max selections
            if len(submission.selections) > options.maxSelections:
                return False, f"Too many selections (max: {options.maxSelections})"

        elif vote_type == "ranked_order":
            options = RankedOrderOptions(**options_dict)
            submission = RankedOrderSubmission(**submission_dict)
            # Check if all ranked items are in options
            invalid = [r for r in submission.rankings if r not in options.options]
            if invalid:
                return False, f"Invalid options in ranking: {invalid}"
            # Check if must rank all
            if options.mustRankAll and len(submission.rankings) != len(options.options):
                return False, f"Must rank all {len(options.options)} options"

        elif vote_type == "point_distribution":
            options = PointDistributionOptions(**options_dict)
            submission = PointDistributionSubmission(**submission_dict)
            # Check if all options are valid
            invalid = [opt for opt in submission.points.keys() if opt not in options.options]
            if invalid:
                return False, f"Invalid options: {invalid}"
            # Check total points
            total = sum(submission.points.values())
            if total != options.totalPoints:
                return False, f"Points must total {options.totalPoints} (got {total})"
            # Check max points per option
            if options.maxPointsPerOption is not None:
                for opt, pts in submission.points.items():
                    if pts > options.maxPointsPerOption:
                        return False, f"Option '{opt}' exceeds max points ({options.maxPointsPerOption})"
        else:
            return False, f"Unknown vote type: {vote_type}"

        return True, None

    except Exception as e:
        return False, str(e)


def calculate_vote_status(start_time: datetime, end_time: datetime) -> str:
    """
    Calculate vote status based on current time.
    Returns: 'active', 'future', or 'past'
    """
    now = datetime.utcnow()
    if now >= end_time:
        return 'past'
    elif now >= start_time:
        return 'active'
    else:
        return 'future'
