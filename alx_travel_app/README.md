# alx_travel_app
Django task from ALX

# ALX Travel App 0x01

This project contains API endpoints for Listings and Bookings using Django REST Framework.

## API Features
- CRUD for Listings
- CRUD for Bookings
- RESTful endpoints
- Swagger auto-documentation

## How to Run

### 1. Install Dependencies
pip install -r requirements.txt

### 2. Setup Environment
Create a .env file:

DEBUG=True
SECRET_KEY=your-secret-key
DB_NAME=alx
DB_USER=alx
DB_PASSWORD=1234
DB_HOST=127.0.0.1
DB_PORT=3306

### 3. Run Migrations
python3 manage.py makemigrations
python3 manage.py migrate

### 4. Start Server
python3 manage.py runserver

### 5. API Endpoints
GET    /api/listings/  
POST   /api/listings/  
GET    /api/listings/<id>/  
PUT    /api/listings/<id>/  
DELETE /api/listings/<id>/  

Same for /api/bookings/

### 6. Swagger Documentation
Visit:
http://127.0.0.1:8000/swagger/
