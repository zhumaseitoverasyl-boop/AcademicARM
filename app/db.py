import os
from contextlib import contextmanager
import pyodbc

def connect(database=None,autocommit=False):
    def esc(v):return '{'+str(v).replace('}','}}')+'}'
    data={'DRIVER':os.getenv('DB_DRIVER','ODBC Driver 18 for SQL Server'),'SERVER':os.getenv('DB_SERVER','localhost'),
          'DATABASE':database or os.getenv('DB_NAME','AcademicARM'),'Encrypt':os.getenv('DB_ENCRYPT','yes'),
          'TrustServerCertificate':os.getenv('DB_TRUST_SERVER_CERTIFICATE','no')}
    if os.getenv('DB_TRUSTED_CONNECTION','yes')=='yes':data['Trusted_Connection']='yes'
    else:data.update(UID=os.environ['DB_USER'],PWD=os.environ['DB_PASSWORD'])
    cn=pyodbc.connect(';'.join(k+'='+esc(v) for k,v in data.items()),autocommit=autocommit,timeout=5)
    cn.timeout=15
    return cn

def rows(cn,sql,params=()):
    cur=cn.execute(sql,*params)
    cols=[c[0] for c in cur.description]
    return [dict(zip(cols,r)) for r in cur.fetchall()]

def one(cn,sql,params=()):
    r=rows(cn,sql,params);return r[0] if r else None

@contextmanager
def transaction(write=False):
    cn=connect()
    try:
        cn.execute('SET XACT_ABORT ON; SET LOCK_TIMEOUT 10000;')
        if write:
            cn.execute("""DECLARE @r int; EXEC @r=sys.sp_getapplock @Resource=N'AcademicARM-write',
                @LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=10000;
                IF @r<0 THROW 51000,'Write lock timeout',1;""")
        yield cn
        cn.commit()
    except Exception:
        cn.rollback();raise
    finally:cn.close()

def insert(cn,table,data):
    cols=','.join('['+k+']' for k in data)
    return cn.execute(f'INSERT dbo.[{table}] ({cols}) OUTPUT INSERTED.id VALUES ({",".join("?" for _ in data)})',*data.values()).fetchone()[0]

def update(cn,table,id,data):
    cn.execute(f'UPDATE dbo.[{table}] SET '+','.join('['+k+']=?' for k in data)+' WHERE id=?',*data.values(),id)

def audit(cn,user_id,action,entity,id=None,details=''):
    insert(cn,'AuditLog',dict(user_id=user_id,action=action,entity=entity,entity_id=id,details=details))
