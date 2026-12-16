"""BookFlow RGR4: read-only analytics API on the unchanged RGR3 database."""
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Annotated
import os
import sqlite3
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, create_model
from .queries import REPORTS, QUALITY

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATE = date(2026, 12, 4)
app = FastAPI(title='BookFlow Analytics API', version='1.0.0',
    description='Read-only classroom prototype. Readers and loans are synthetic (seed 10).')
AsOf = Annotated[date, Query(description='Control date for overdue loans, ISO YYYY-MM-DD')]
Search = Annotated[str, Query(max_length=100, description='Case-insensitive substring filter across row values')]
Limit = Annotated[int, Query(ge=1, le=1000, description='Maximum returned rows, after filtering')]
Offset = Annotated[int, Query(ge=0, description='Number of filtered rows to skip')]

class Error(BaseModel):
    detail: str
class Overview(BaseModel):
    as_of: date
    synthetic: bool
    books: int
    readers: int
    loans: int
    overdue: int
class CatalogItem(BaseModel):
    key: str
    title: str
    role: str
    task: str
    decision: str
class Quality(BaseModel):
    synthetic: bool
    checks: dict[str, list[dict]]
    violations: dict[str, int]

# Column types are explicit in the generated OpenAPI schemas.
FIELDS = {
 'popular': dict(id=int, title=str, loans=int),
 'authors': dict(id=int, name=str, loans=int, books=int),
 'overdue': dict(id=int, display_name=str, title=str, due_on=str, overdue_days=int),
 'cohorts': dict(cohort=str, loans=int, active_readers=int),
 'monthly': dict(month=str, loans=int),
 'long_returns': dict(id=int, title=str, avg_days=float, returned_loans=int),
 'unused': dict(id=int, title=str, download_count=int),
 'subjects': dict(id=int, name=str, books=int, loans=int),
 'above_average': dict(id=int, display_name=str, loans=int),
 'late_rate': dict(cohort=str, returned_loans=int, late_returns=int, late_percent=float),
}

def connect():
    path = Path(os.environ.get('BOOKFLOW_DB', ROOT / 'data/bookflow.sqlite3')).resolve()
    connection = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=2)
    connection.row_factory = sqlite3.Row
    return connection

def execute_report(key, as_of):
    try:
        with closing(connect()) as connection:
            cursor = connection.execute(REPORTS[key].sql, {'as_of': as_of.isoformat()})
            return [column[0] for column in cursor.description], [dict(row) for row in cursor]
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail='Database unavailable') from error

@app.get('/health', response_model=dict[str, str], responses={503: {'model': Error}},
         summary='Check application and database readiness')
def health():
    try:
        with closing(connect()) as connection:
            connection.execute('SELECT COUNT(*) FROM books').fetchone()
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail='Database unavailable') from error
    return {'status': 'ok'}

@app.get('/api/overview', response_model=Overview, responses={503: {'model': Error}},
         summary='Read KPI counts and overdue loans')
def overview(as_of: AsOf = DEFAULT_DATE):
    try:
        with closing(connect()) as connection:
            counts = {name: connection.execute('SELECT COUNT(*) FROM ' + name).fetchone()[0]
                      for name in ('books', 'readers', 'loans')}
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail='Database unavailable') from error
    counts['overdue'] = len(execute_report('overdue', as_of)[1])
    return dict(as_of=as_of, synthetic=True, **counts)

@app.get('/api/reports', response_model=list[CatalogItem], summary='List ten analytic questions')
def catalog():
    return [dict(key=key, title=r.title, role=r.role, task=r.task, decision=r.decision)
            for key, r in REPORTS.items()]

@app.get('/api/quality', response_model=Quality, responses={503: {'model': Error}},
         summary='Find duplicate URLs, invalid date order and orphan references')
def quality():
    try:
        with closing(connect()) as connection:
            checks = {key: [dict(row) for row in connection.execute(sql)] for key, sql in QUALITY.items()}
    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail='Database unavailable') from error
    return dict(synthetic=True, checks=checks, violations={k:len(v) for k,v in checks.items()})

def endpoint_for(key):
    def endpoint(as_of: AsOf = DEFAULT_DATE, q: Search = '', limit: Limit = 1000, offset: Offset = 0):
        columns, rows = execute_report(key, as_of)
        filtered = [row for row in rows if q.casefold() in ' '.join(str(v) for v in row.values()).casefold()]
        report = REPORTS[key]
        return dict(key=key, title=report.title, role=report.role, task=report.task,
                    decision=report.decision, as_of=as_of, synthetic=True, columns=columns,
                    total=len(filtered), offset=offset, limit=limit, rows=filtered[offset:offset+limit])
    endpoint.__name__ = 'read_' + key
    return endpoint

for key, fields in FIELDS.items():
    name = ''.join(part.title() for part in key.split('_'))
    row_model = create_model(name + 'Row', **{k:(t, ...) for k,t in fields.items()})
    response_model = create_model(name + 'Response', key=(str,...), title=(str,...),
        role=(str,...), task=(str,...), decision=(str,...), as_of=(date,...), synthetic=(bool,...),
        columns=(list[str],...), total=(int,...), offset=(int,...), limit=(int,...), rows=(list[row_model],...))
    app.add_api_route('/api/reports/' + key, endpoint_for(key), methods=['GET'],
                     response_model=response_model, summary=REPORTS[key].title,
                     description=f'RGR3 SQL query: {key}. Read-only; no arbitrary SQL parameter.',
                     responses={503: {'model': Error}}, tags=['analytics'])

# Local fallback serves the same frontend from this process. Docker uses a separate Nginx container.
@app.get('/', include_in_schema=False)
def dashboard():
    return FileResponse(ROOT / 'web/index.html')
