# Car Dealer CRM (Flask + MySQL)

## Setup (VS Code)
1. Install Python 3 and MySQL Server (with MySQL Workbench). Open this folder in VS Code (File > Open Folder).
2. Terminal in VS Code (Ctrl+`):
   - `python -m venv venv`
   - Windows: `venv\Scripts\activate`   Mac/Linux: `source venv/bin/activate`
   - `pip install -r requirements.txt`
3. Create the database: open `schema.sql` in MySQL Workbench and run it (lightning bolt),
   or in a terminal: `mysql -u root -p < schema.sql`
4. In `app.py`, replace `YOUR_PASSWORD` with your MySQL root password.
5. Run: `python app.py` then open http://127.0.0.1:5000

## Where things are
- `schema.sql`  tables (from your relational mapping) + sample data
- `app.py`      all pages (routes) and SQL
- `templates/`  one HTML file per page
