@echo off
REM Copy to setenv.bat, fill in your own values, and NEVER commit setenv.bat (it is in .gitignore).
REM Run in Command Prompt (cmd), not PowerShell:  setenv
set GCS_KEY_ID=your-hmac-access-id
set GCS_SECRET=your-hmac-secret
set PG_HOST=your-cloud-sql-public-ip
set PG_PASSWORD=your-postgres-password
set "MONGO_URI=mongodb+srv://USER:PASSWORD@your-cluster.mongodb.net/"
