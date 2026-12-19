from core.security import hash_password, verify_password

# Original password
password = "Empireae@123"

# Hash the password
hashed_password = hash_password(password)

print("Original password:", password)
print("Hashed password:", hashed_password)

# Verify correct password
print("Correct password:", verify_password(password, hashed_password))

# Verify incorrect password
print("Wrong password:", verify_password("WrongPassword123", hashed_password))