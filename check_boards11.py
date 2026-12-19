"""Optional live read-only probe for the six extra public boards."""
from backend.services.sources11 import expand

if __name__=='__main__':
    _,report=expand({'total_jobs_found':0,'jobs':[]},dict(preferred_roles=[],preferred_locations=[],max_experience=1,work_modes=[],job_types=[],excluded_companies=[]))
    for item in report[1:]:
        print(item['source'],item['board'],item['error'] or str(item['count'])+' listings fetched')
