# Hotel Reservation and Management System

## Project Overview
A web-based hotel reservation application developed using Python Flask, MySQL, HTML, CSS, and JavaScript.

## Main Features
- Customer registration and login
- View room types, prices, availability, and amenities
- Create hotel reservations
- Calculate reservation amounts based on room price and number of nights
- Record payment details
- View customer reservations and dashboard information
- View hotel management summaries

## Technology Stack
- Frontend: HTML, CSS, JavaScript
- Backend: Python Flask
- Database: MySQL

## Project Structure
- `app.py` – Flask application and backend routes
- `templates/` – HTML pages
- `static/` – CSS, JavaScript, and images
- `database/important_queries.sql` – SQL query examples
- `database/schema.sql` – Database schema script
- `TEST_CASES.md` – Test scenarios and results

## Setup and Execution
1. Install Python and MySQL.
2. Create the `hotel_reservation` database and its tables using the supplied SQL script.
3. Configure the MySQL connection settings in `app.py`.
4. Install the required Python packages from `requirements.txt`.
5. Run `python app.py`.
6. Open the local URL displayed in the terminal.

## Notes
- Use test accounts for demonstrations.
- Payment processing is simulated; no real payment gateway is integrated.
- Configure database credentials securely before deployment.