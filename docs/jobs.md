# Jobs

The `client.jobs` resource covers everything about job postings: live search,
fetching a single job, market insights, and bulk exports + streaming.

All examples use a sync client; every method exists on `AsyncClient` with the
same signature (just `await` it).

```python
import hirebase
client = hirebase.Client(api_key="sk_live_...")
```

---

## `jobs.search(query=None, *, page=None, limit=None, return_type=None, return_meta=False)`

Search jobs with filters. Returns a `JobSearchResult` (iterable, indexable).

```python
result = client.jobs.search({
    "job_titles": ["Software Engineer", "Product Engineer"],
    "locations": [{"city": "San Francisco", "region": "California",
                   "country": "United States"}],
    "geofilter_params": {"mode": "auto", "radius": 35, "unit": "mi"},
    "location_types": ["Remote", "Hybrid", "In-Person"],
    "limit": 20,
})

print(result.total_count)   # total matches across all pages
print(result.total_pages)
for job in result:          # iterate the current page
    print(job.job_title, "@", job.company_name, "—", job.salary_range)
```

`page` and `limit` can be passed as keyword arguments and override anything in
the query body:

```python
page_2 = client.jobs.search(query, page=2, limit=50)
```

### Typed query objects

You can pass a plain `dict` or build a typed `JobQuery`. Booleans are accepted
natively and converted to the API's `"true"` convention; unknown keys pass
through untouched.

```python
from hirebase import JobQuery, SalaryRange, YoeRange

query = JobQuery(
    job_titles=["Backend Engineer"],
    keywords=["python", "kubernetes"],
    salary=SalaryRange(min=150_000, currency="USD"),
    yoe=YoeRange(min=3, max=8),
    geo_locations=[{"city": "Austin", "region": "Texas", "country": "United States"}],
    geofilter_params={"mode": "auto", "radius": 35, "unit": "mi"},
    location_types=["Remote", "Hybrid", "In-Person"],
    visa=True,
    sort_by="date_posted",
    sort_order="desc",
)
result = client.jobs.search(query)
```

### Common filter fields

| Field | Type | Notes |
|---|---|---|
| `job_titles` | `list[str]` | Titles to match. Each title is AND-of-words, titles are OR'd. |
| `keywords` | `list[str]` | **Hard must** (at least one keyword) on description / skills / technologies / benefits — **not** `job_title`. Use titles for role recall, not keywords. |
| `company_names` | `str \| list[str]` | Exact company name(s); alias `company_name` |
| `company_slugs` | `str \| list[str]` | Hirebase company slug(s); alias `company_slug` |
| `geo_locations` | `list[Location]` | **Alias: `locations`** — `{city, region, country}` only. Do **not** send `coordinates` on the filter (`[lon, lat]` is HTTP 422). The API geocodes. |
| `geofilter_params` | `GeoFilterParams` | `{mode, radius, unit}`. `mode="auto"` (default) → `geoWithin` circle when a city is present, phrase-match otherwise. App default radius is 25mi. |
| `location_group` | `str` | Predefined group, e.g. `"Bay_Area"` |
| `location_types` | `list[str]` | Canonical: `Remote`, `Hybrid`, `In-Person` (`On-site` does not match) |
| `experience` | `list[str]` | YOE bands: `Entry`, `Mid`, `Senior`, ... |
| `yoe` | `YoeRange` | `{min, max}` years |
| `salary` | `SalaryRange` | `{min, max, currency}` |
| `currency` | `str` | e.g. `"USD"` |
| `job_types` | `list[str]` | `Full-time`, `Contract`, ... |
| `industry` / `sub_industry` | `str \| list[str]` | Taxonomy filters |
| `days_ago` | `int` | Posted within N days |
| `date_posted` | `str` | e.g. `"2025-12-01"` |
| `visa` | `bool` | Only visa-sponsoring jobs |
| `include_expired` | `bool` | Include expired postings |
| `hide_recruiting_agencies` | `bool` | Drop agency listings |
| `max_ghost_score` | `int` | 0-100. Keep jobs with this `ghost_score` or lower, and jobs with none. Use `69` to leave out ghost jobs (very old or evergreen postings). |
| `sort_by` | `str` | `relevance`, `date_posted`, `salary`, ... |
| `page` / `limit` | `int` | Pagination |

---

## Per-call usage metadata (`return_meta=True`)

Every metered method (`search`, `get`, `vsearch`, `neural_search`, `insights`,
`estimate`, `expired`, `export`, `export_expired`, `salary_benchmark`, and the
`companies` equivalents) accepts `return_meta=True`. The call then returns a
`(result, meta)` tuple, where `meta` is a `hirebase.ResponseMeta`:

```python
jobs, meta = client.jobs.search(query, limit=50, return_meta=True)
meta.status_code          # 200
meta.request_id           # X-Request-Id, if the server sent one
meta.usage                # hirebase.UsageSnapshot from Hirebase-Usage-*, or None
meta.usage.included_remaining
```

Without the flag the return shape is unchanged. When a block-mode plan is at
its cap the call raises `QuotaExceededError` instead; the same snapshot is on
`err.usage`.

## `jobs.get(job_id, *, return_type=None, return_meta=False)`

Fetch a single job by its id. Returns a `Job`.

```python
job = client.jobs.get("6958cfd211e2763c3491ef8b")
print(job.job_title, job.description)
print(job.technologies, job.skills, job.benefits)
print(job.salary_range, job.yoe_range, job.experience_level)
```

Jobs also carry Hirebase scores when available: `compensation_value_score`,
`growth_score`, `prestige_score`, `flexibility_score`, etc.

`ghost_score` (0-100, or `None`) is the risk that a posting is stale or evergreen,
and `ghost_reasons` lists what raised it. 70 or more means the employer's page
dates the posting 2+ years back (LinkedIn: 1+), it is a talent pool or general
application, or it is 1-2 years old and was reposted unchanged. About 5% of live
jobs score that high. Most are still open on the employer's page, just very old.

---

## `jobs.insights(query=None, *, return_type=None, return_meta=False)`

Live, search-driven market insights for the cohort matching `query` (accepts the
same filter shape as `search`). Returns a `JobInsights`.

```python
insights = client.jobs.insights({"job_titles": ["Data Scientist"],
                                  "location_types": ["Remote"]})

h = insights.headline
print(h.total_count, h.median_salary, h.pct_remote, h.top_company)

s = insights.salary
print(s.p25, s.p50, s.p75, s.p90, s.currency)
for b in s.histogram:
    print(b.lower, b.upper, b.count)

print(insights.top_technologies[:5])
print(insights.top_companies[:5])
```

`JobInsights` types the `headline` and `salary` blocks; the many split/top-N
lists (e.g. `top_skills`, `industry_split`, `level_breakdown`) are lists of
dicts, and new sections are preserved automatically.

---

## `jobs.neural_search(...)`

Hybrid **lexical + semantic** search ([API reference](https://www.hirebase.org/docs/api-reference/jobs/neural-search-post)). Combine traditional filters with vector similarity from a text query, embeddings, job references, or a stored resume.

Returns a `JobSearchResult`; each job may include `vector_score` (0.0–1.0).

```python
# Text query + lexical filters
result = client.jobs.neural_search(
    text="senior backend engineer building distributed systems",
    lexical={
        "location_types": ["Remote", "Hybrid"],
        "experience": ["Senior"],
        "days_ago": 30,
        "limit": 10,
    },
)

# Similar to an existing job (by id, Job object, or company/job slug)
result = client.jobs.neural_search(
    job="6958cfd211e2763c3491ef8b",
    lexical={"limit": 10},
)
result = client.jobs.neural_search(
    company_slug="stripe",
    job_slug="software-engineer-abc123",
    lexical={"limit": 10},
)

# Match jobs to an uploaded resume (public flow)
result = client.jobs.neural_search(
    resume_id=resume.id,
    lexical={"location_types": ["Remote"]},
)

# [Enterprise] Enterprise API (paid customers) use an embedding from resumes.embed()
embed = client.resumes.embed("./resume.pdf")
result = client.jobs.neural_search(
    vectors=[embed.embedding],
    lexical={"job_titles": ["Software Engineer"]},
)
```

### Typed request

```python
from hirebase import NeuralSearchQuery, NeuralVectorQuery, JobQuery

result = client.jobs.neural_search(
    NeuralSearchQuery(
        vector=NeuralVectorQuery(
            query="machine learning engineer",
            score_threshold=0.0,
        ),
        lexical=JobQuery(
            location_types=["Remote"],
            limit=5,
        ),
    )
)
```

### Vector shortcuts

| Parameter | Maps to |
|-----------|---------|
| `text` / `query_text` | `vector.query` |
| `vectors` | `vector.vectors` (768-d each) |
| `job_ids` | `vector.job_ids` |
| `job` / `jobs` | Appended to `vector.job_ids` |
| `resume_id` / `artifact_id` | `vector.artifact_id` |
| `company_slug` + `job_slug` | Resolved to a job id, then `vector.job_ids` |

At least one vector or lexical signal is required by the API.

---

## Exporting jobs

Exports run as a server-side [task](./tasks.md) and produce a downloadable file.

### `jobs.export(query=None, *, format="json")` → `Task`

```python
task = client.jobs.export(query, format="json")   # or format="csv"

# Poll until done -> (success, result)
success, result = client.tasks.poll(task)
if not success:
    raise RuntimeError(f"Export failed: {result.error}")

# result is a dict with: download_url, file_size, record_count, expiry_time
client.stream_file(result["download_url"], file_path="./jobs.json")
```

See [Tasks](./tasks.md) for polling options (`interval`, `timeout`,
`on_progress`).

---

## Salary benchmarking

### `jobs.salary_benchmark(payload=None, **fields)` → `Task`

Queues a posted-salary report. The cloud worker expands titles, searches live
and expired jobs, and writes the report onto the task result. Pass a dict,
keyword fields, or a typed `SalaryBenchmarkRequest`.

```python
from hirebase import SalaryBenchmarkRequest

task = client.jobs.salary_benchmark(
    SalaryBenchmarkRequest(
        job_title="Senior Software Engineer",
        yoe_range={"min": 5, "max": 10},
        geo_locations=[{"country": "United States"}],
        days_ago=90,
    )
)
success, report = client.tasks.poll(task, interval=5, timeout=900)
if success:
    print(report["market"]["salary"]["p50"], report["confidence"]["grade"])
```

Same method on `AsyncClient`:

```python
async with hirebase.AsyncClient() as client:
    task = await client.jobs.salary_benchmark(
        job_title="Senior Software Engineer",
        geo_locations=[{"country": "United States"}],
    )
    success, report = await client.tasks.poll(task, interval=5, timeout=900)
```

`public_url` wins when both a posting URL and manual fields are sent.

See [Tasks](./tasks.md) for polling options (`interval`, `timeout`,
`on_progress`).

### Downloading: `client.stream_file(url, *, file_path)`

Streams a URL to disk without buffering the whole body. Returns the path.

```python
client.stream_file(result["download_url"], file_path="./exports/jobs.json")
```

---

## Streaming jobs (constant memory)

### `jobs.stream_file(path, *, return_type=None, format=None)`

Stream jobs out of a local export file — JSON Lines, a JSON array, or CSV.
Format is detected from the extension; override with `format="csv"` etc.

```python
# Typed Job objects (default)
for job in client.jobs.stream_file("./jobs.json"):
    print(job.job_title)

# Raw dicts
for row in client.jobs.stream_file("./jobs.json", return_type=dict):
    ...
```

> JSON **array** exports require the optional `ijson` dependency
> (`pip install "hirebase[streaming]"`). JSON Lines and CSV need nothing extra.

### `jobs.stream_url(url, *, return_type=None)`

Stream jobs **directly from the export URL** without saving to disk (JSON Lines
exports only).

```python
for job in client.jobs.stream_url(result["download_url"]):
    print(job.job_title)
```

On the async client, `stream_url` is an async generator:

```python
async for job in async_client.jobs.stream_url(url):
    ...
```

---

## See also

- [Tasks](./tasks.md) — polling the export task to completion
- [Companies](./companies.md) — company-scoped jobs and insights
