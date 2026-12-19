import sys
sys.path.insert(0, 'C:\\Users\\nashm\\Downloads\\EMPIREAE_CRM\\backend')

from app.database.database import SessionLocal
from app.models.employee import Employee
from app.core.security import verify_password, hash_password

db = SessionLocal()
emp = db.query(Employee).filter(Employee.employee_id == 'EMP001').first()

print('Password hash:', emp.password_hash[:60] + '...')

test_hash = hash_password('TestPass123!')
print('Test hash format:', test_hash[:60] + '...')

if emp.password_hash.startswith('$argon2id'):
    print('Hash is valid argon2id format')
else:
    print('Hash format issue')

# Test if verify_password works
result = verify_password('TestPass123!', test_hash)
print('Self-verify test hash:', result)

db.close()
