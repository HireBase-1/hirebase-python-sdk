"""Job models: the typed ``Job`` document, search filters, and salary benchmarks."""

from __future__ import annotations

from typing import List, Optional, Union

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from .base import BoundModel, ResponseModel
from .common import GeoFilterParams, Location, SalaryRange, YoeRange

# Filter fields the API expects as the string "true" rather than a JSON bool.
# We accept real booleans in the SDK and convert on the way out.
_STRING_BOOL_FIELDS = (
    "include_yoe",
    "include_no_salary",
    "visa",
    "include_expired",
    "hide_seen_jobs",
    "hide_recruiting_agencies",
    "filter_incomplete_jobs",
    "return_raw_description",
)


class Job(BoundModel):
    """A single job posting.

    Bound to its client so future helpers can be added without changing call
    sites. Unknown fields from the API are preserved.
    """

    id: Optional[str] = Field(default=None, validation_alias=AliasChoices("id", "_id"))
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    description: Optional[str] = None
    description_raw: Optional[str] = None
    requirements_summary: Optional[str] = None

    application_link: Optional[str] = None
    company_link: Optional[str] = None
    company_logo: Optional[str] = None
    job_board: Optional[str] = None
    job_board_link: Optional[str] = None

    company_slug: Optional[str] = None
    job_slug: Optional[str] = None

    job_type: Optional[Union[str, List[str]]] = None
    location_type: Optional[Union[str, List[str]]] = None
    location_raw: Optional[str] = None
    locations: Optional[List[Location]] = None

    date_posted: Optional[str] = None
    expired: Optional[bool] = None

    salary_range: Optional[SalaryRange] = None
    yoe_range: Optional[YoeRange] = None
    experience_level: Optional[str] = None
    education_level: Optional[str] = None

    job_categories: Optional[List[str]] = None
    technologies: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    benefits: Optional[List[str]] = None
    team: Optional[str] = None

    visa_sponsored: Optional[bool] = None
    recruiter_agency: Optional[bool] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None

    # Hirebase scores (0-1). Present on detailed responses.
    coolness_score: Optional[float] = None
    flexibility_score: Optional[float] = None
    compensation_value_score: Optional[float] = None
    benefits_score: Optional[float] = None
    impact_autonomy_score: Optional[float] = None
    prestige_score: Optional[float] = None
    growth_score: Optional[float] = None

    # 0-100, or None when there is nothing to judge by. 70+ means the posting is
    # very old or evergreen (a talent pool or general application), not that it
    # is closed. ``ghost_reasons`` names what raised it.
    ghost_score: Optional[int] = None
    ghost_reasons: Optional[List[str]] = None

    score: Optional[float] = None
    vector_score: Optional[float] = Field(
        default=None,
        description="Semantic similarity score from neural search (0.0–1.0).",
    )

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        return f"Job(title={self.job_title!r}, company={self.company_name!r})"


class JobQuery(BaseModel):
    """Typed filter for job search / export / insights.

    Every field is optional. Booleans are converted to the API's string-"true"
    convention automatically. ``locations`` is accepted as an alias for
    ``geo_locations`` for convenience.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    # Text
    job_titles: Optional[List[str]] = None
    keywords: Optional[List[str]] = None
    company_keywords: Optional[List[str]] = None
    company_names: Optional[Union[str, List[str]]] = Field(
        default=None, validation_alias=AliasChoices("company_names", "company_name")
    )
    company_slugs: Optional[Union[str, List[str]]] = Field(
        default=None, validation_alias=AliasChoices("company_slugs", "company_slug")
    )

    # Location
    geo_locations: Optional[List[Location]] = Field(
        default=None, validation_alias=AliasChoices("geo_locations", "locations")
    )
    geofilter_params: Optional[GeoFilterParams] = None
    location_group: Optional[str] = None
    location_types: Optional[List[str]] = None

    # Experience
    experience: Optional[List[str]] = None
    experience_levels: Optional[List[str]] = None
    yoe: Optional[YoeRange] = None
    include_yoe: Optional[bool] = None

    # Company
    company_types: Optional[List[str]] = None

    # Date
    date_posted: Optional[str] = None
    days_ago: Optional[int] = None
    month: Optional[str] = None

    # Salary
    salary: Optional[SalaryRange] = None
    include_no_salary: Optional[bool] = None
    currency: Optional[str] = None

    # Job type / taxonomy
    job_types: Optional[List[str]] = None
    job_category: Optional[List[str]] = None
    industry: Optional[Union[str, List[str]]] = None
    sub_industry: Optional[Union[str, List[str]]] = None
    job_board: Optional[Union[str, List[str]]] = None

    # Flags
    visa: Optional[bool] = None
    include_expired: Optional[bool] = None
    hide_recruiting_agencies: Optional[bool] = None
    filter_incomplete_jobs: Optional[bool] = None
    return_raw_description: Optional[bool] = None

    # Keep jobs with this ``ghost_score`` or lower, and jobs with none (69 leaves
    # out ghost jobs). Must default to None: the API rejects unknown fields, so
    # it is only sent when set.
    max_ghost_score: Optional[int] = None

    # Pagination / sorting
    sort_by: Optional[str] = None
    sort_order: Optional[str] = None
    page: Optional[int] = None
    limit: Optional[int] = None

    def to_payload(self) -> dict:
        """Serialize to the exact JSON body the API expects."""
        raw = self.model_dump(exclude_none=True, by_alias=False)
        for field in _STRING_BOOL_FIELDS:
            if isinstance(raw.get(field), bool):
                raw[field] = "true" if raw[field] else None
        return {k: v for k, v in raw.items() if v is not None}


def coerce_query(query: Optional[Union[JobQuery, dict]]) -> JobQuery:
    """Normalize a user-supplied query (dict or JobQuery) into a JobQuery."""
    if query is None:
        return JobQuery()
    if isinstance(query, JobQuery):
        return query
    if isinstance(query, dict):
        return JobQuery(**query)
    raise TypeError(
        f"query must be a JobQuery or dict, got {type(query).__name__}"
    )


class SalaryBenchmarkRequest(BaseModel):
    """Body for ``POST /v2/jobs/salary-benchmark``.

    Queue a posted-salary report. Poll the returned task with
    ``client.tasks.poll``. ``public_url`` wins when both a posting URL and
    manual fields are sent.
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    public_url: Optional[str] = None
    job_title: Optional[str] = None
    job_titles: Optional[List[str]] = None
    yoe_range: Optional[YoeRange] = None
    yoe: Optional[YoeRange] = None
    description: Optional[str] = None
    salary_range: Optional[SalaryRange] = None
    geo_locations: Optional[List[Location]] = Field(
        default=None, validation_alias=AliasChoices("geo_locations", "locations")
    )
    location_types: Optional[List[str]] = None
    industry: Optional[List[str]] = None
    sub_industry: Optional[List[str]] = None
    experience_levels: Optional[List[str]] = None
    days_ago: int = 90
    # None = server default (currently: include expired postings). Only sent when
    # set, so the SDK keeps working against API versions that predate the field.
    include_expired: Optional[bool] = None
    notify: bool = False

    def to_payload(self) -> dict:
        """Serialize to the JSON body the API expects."""
        raw = self.model_dump(exclude_none=True, by_alias=False)
        if raw.get("yoe_range") is None and raw.get("yoe") is not None:
            raw["yoe_range"] = raw.pop("yoe")
        else:
            raw.pop("yoe", None)
        return raw


def coerce_salary_benchmark(
    payload: Optional[Union[SalaryBenchmarkRequest, dict]] = None,
    **fields: object,
) -> SalaryBenchmarkRequest:
    """Normalize a dict, model, or keyword fields into a request."""
    data: dict = {}
    if isinstance(payload, SalaryBenchmarkRequest):
        data.update(payload.model_dump(exclude_none=True))
    elif payload is None:
        pass
    elif isinstance(payload, dict):
        data.update(payload)
    else:
        raise TypeError(
            "payload must be a SalaryBenchmarkRequest or dict, "
            f"got {type(payload).__name__}"
        )
    for key, value in fields.items():
        if value is not None:
            data[key] = value
    return SalaryBenchmarkRequest(**data)


class JobSearchResult(ResponseModel):
    """Paginated result of a job search.

    Iterating over the result iterates over its jobs.
    """

    jobs: List[Job] = Field(default_factory=list)
    total_count: int = 0
    company_count: int = 0
    page: int = 1
    limit: int = 0
    total_pages: int = 0

    def __iter__(self):  # type: ignore[override]
        return iter(self.jobs)

    def __len__(self) -> int:
        return len(self.jobs)

    def __getitem__(self, index):
        return self.jobs[index]


class JobContactsRequest(BaseModel):
    """Body for ``POST /v2/jobs/contacts`` (Hiring Manager Contacts API).

    Queue research for the likely hiring managers and recruiters behind one
    posting. Poll the returned task with ``client.tasks.poll``; the result
    holds ``contacts`` (name, role, LinkedIn ``profile_url``) and, when
    requested, ``email`` / ``email_status`` / ``phone_number`` per contact plus
    ``reveals`` counts. Reveals cost extra and are billed only when found.
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    job_id: str
    reveal_email: bool = False
    reveal_phone: bool = False

    def to_payload(self) -> dict:
        return self.model_dump(exclude_none=True)


class ContactRevealRequest(BaseModel):
    """Body for ``POST /v2/contacts/reveal``.

    Reveal a work email and/or direct phone number for one contact you
    already have, by LinkedIn profile URL. Poll the returned task with
    ``client.tasks.poll``. Billed per value actually found.
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    linkedin_url: str
    name: Optional[str] = None
    reveal_email: bool = True
    reveal_phone: bool = False

    def to_payload(self) -> dict:
        return self.model_dump(exclude_none=True)


def coerce_job_contacts(
    payload: Optional[Union[JobContactsRequest, dict, str]] = None, **fields: object
) -> JobContactsRequest:
    """Accept a job id string, a dict, a model, or keyword fields."""
    if isinstance(payload, JobContactsRequest):
        data = payload.model_dump(exclude_none=True)
    elif isinstance(payload, str):
        data = {"job_id": payload}
    elif isinstance(payload, dict):
        data = dict(payload)
    elif payload is None:
        data = {}
    else:
        raise TypeError(f"payload must be a JobContactsRequest, dict or job id, got {type(payload).__name__}")
    data.update({k: v for k, v in fields.items() if v is not None})
    return JobContactsRequest(**data)


def coerce_contact_reveal(
    payload: Optional[Union[ContactRevealRequest, dict, str]] = None, **fields: object
) -> ContactRevealRequest:
    """Accept a LinkedIn URL string, a dict, a model, or keyword fields."""
    if isinstance(payload, ContactRevealRequest):
        data = payload.model_dump(exclude_none=True)
    elif isinstance(payload, str):
        data = {"linkedin_url": payload}
    elif isinstance(payload, dict):
        data = dict(payload)
    elif payload is None:
        data = {}
    else:
        raise TypeError(f"payload must be a ContactRevealRequest, dict or LinkedIn URL, got {type(payload).__name__}")
    data.update({k: v for k, v in fields.items() if v is not None})
    return ContactRevealRequest(**data)
