import os
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for,session
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)
app.secret_key = "hotel_reservation_review_2026_change_this"
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="hotel_reservation",
)


def get_cursor():
    """Create a fresh cursor for each request/query group."""
    return db.cursor()


# =========================================================
# HOME
# =========================================================
@app.route("/")
def home():
    return render_template("index.html")


# =========================================================
# LOGIN
# =========================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""

        if not email or not password:
            return "Please enter email and password.", 400

        cursor = get_cursor()
        try:
            cursor.execute(
                """
                SELECT id, full_name, email
                FROM users
                WHERE email = %s AND password = %s
                """,
                (email, password),
            )
            user = cursor.fetchone()
        finally:
            cursor.close()

        if user:
            session.clear()
            session["user_id"] = user[0]
            session["user_name"] = user[1]
            session["user_email"] = user[2]
            return redirect(url_for("dashboard"))

        return "Invalid email or password.", 401

    return render_template("login.html")


# =========================================================
# LOGOUT
# =========================================================
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

# =========================================================
# CUSTOMER DASHBOARD
# =========================================================
@app.route("/dashboard")
def dashboard():
    if "user_email" not in session:
        return redirect(url_for("login"))

    cursor = get_cursor()
    try:
        cursor.execute(
            """
            SELECT res.Reservation_ID, c.Full_Name, r.Room_Number,
                   r.Room_Type, res.Check_In_Date, res.Check_Out_Date,
                   res.Number_of_Guests, res.Total_Amount,
                   res.Booking_Status
            FROM RESERVATION res
            JOIN CUSTOMER c ON res.Customer_ID = c.Customer_ID
            JOIN ROOM r ON res.Room_ID = r.Room_ID
            WHERE LOWER(TRIM(c.Email)) = LOWER(TRIM(%s))
            ORDER BY res.Reservation_ID DESC
            """,
            (session["user_email"],),
        )
        reservations = cursor.fetchall()

        cursor.execute(
            """
            SELECT COUNT(*),
                   COALESCE(SUM(
                       CASE
                           WHEN Booking_Status <> 'Cancelled'
                           THEN Total_Amount
                           ELSE 0
                       END
                   ), 0)
            FROM RESERVATION res
            JOIN CUSTOMER c ON res.Customer_ID = c.Customer_ID
            WHERE LOWER(TRIM(c.Email)) = LOWER(TRIM(%s))
            """,
            (session["user_email"],),
        )
        total_reservations, total_amount = cursor.fetchone()
    finally:
        cursor.close()

    return render_template(
        "dashboard.html",
        reservations=reservations,
        total_reservations=total_reservations,
        total_amount=total_amount,
    )

# =========================================================
# ADMIN DASHBOARD
# =========================================================
@app.route("/admin")
def admin():
    cursor = get_cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM ROOM")
        total_rooms = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM ROOM WHERE Room_Availability = 'Available'")
        available_rooms = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM ROOM WHERE Room_Availability = 'Booked'")
        booked_rooms = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM CUSTOMER")
        total_customers = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM RESERVATION")
        total_reservations = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COALESCE(SUM(Amount_Paid), 0) FROM PAYMENT WHERE Payment_Status = 'Paid'"
        )
        total_revenue = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM PAYMENT WHERE Payment_Status = 'Paid'")
        paid_payments = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT res.Reservation_ID, c.Full_Name, r.Room_Number, r.Room_Type,
                   res.Check_In_Date, res.Check_Out_Date, res.Number_of_Guests,
                   res.Total_Amount, res.Booking_Status
            FROM RESERVATION res
            JOIN CUSTOMER c ON res.Customer_ID = c.Customer_ID
            JOIN ROOM r ON res.Room_ID = r.Room_ID
            ORDER BY res.Reservation_ID ASC
            """
        )
        reservations = cursor.fetchall()

        cursor.execute(
            """
            SELECT Reservation_ID, Payment_No, Payment_Date,
                   Payment_Method, Amount_Paid, Payment_Status
            FROM PAYMENT
            ORDER BY Reservation_ID ASC, Payment_No ASC
            """
        )
        payments = cursor.fetchall()
    finally:
        cursor.close()

    return render_template(
        "admin.html",
        total_rooms=total_rooms,
        available_rooms=available_rooms,
        booked_rooms=booked_rooms,
        total_customers=total_customers,
        total_reservations=total_reservations,
        total_revenue=total_revenue,
        paid_payments=paid_payments,
        reservations=reservations,
        payments=payments,
    )


# =========================================================
# CANCEL RESERVATION
# =========================================================
@app.route("/cancel_reservation/<int:reservation_id>", methods=["POST"])
def cancel_reservation(reservation_id):
    cursor = get_cursor()
    try:
        cursor.execute(
            "SELECT Room_ID, Booking_Status FROM RESERVATION WHERE Reservation_ID = %s",
            (reservation_id,),
        )
        reservation = cursor.fetchone()
        if not reservation:
            return "Reservation not found.", 404

        room_id, booking_status = reservation
        if booking_status == "Cancelled":
            return redirect(url_for("admin"))

        cursor.execute(
            "UPDATE RESERVATION SET Booking_Status = 'Cancelled' WHERE Reservation_ID = %s",
            (reservation_id,),
        )
        cursor.execute(
            """UPDATE PAYMENT
               SET Payment_Status = 'Refund Pending'
               WHERE Reservation_ID = %s AND Payment_Status = 'Paid'""",
            (reservation_id,),
        )

        # Make the room available only when it has no other active reservation.
        cursor.execute(
            """SELECT COUNT(*) FROM RESERVATION
               WHERE Room_ID = %s AND Booking_Status IN ('Pending', 'Confirmed') 
               AND Check_Out_Date > CURDATE()""",
            (room_id,),
        )
        active_reservations = cursor.fetchone()[0]
        if active_reservations == 0:
            cursor.execute(
                "UPDATE ROOM SET Room_Availability = 'Available' WHERE Room_ID = %s",
                (room_id,),
            )
        db.commit()
    except Error:
        db.rollback()
        raise
    finally:
        cursor.close()

    return redirect(url_for("admin"))


# =========================================================
# REGISTER
# =========================================================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not all([full_name, email, phone, password, confirm_password]):
            return "Please fill all required fields.", 400
        if password != confirm_password:
            return "Passwords do not match.", 400

        cursor = get_cursor()
        try:
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                return "An account with this email already exists.", 409

            cursor.execute(
                "INSERT INTO users (full_name, email, phone, password) VALUES (%s, %s, %s, %s)",
                (full_name, email, phone, password),
            )
            db.commit()
        except Error:
            db.rollback()
            raise
        finally:
            cursor.close()

        return "Registration successful!"

    return render_template("register.html")


# =========================================================
# ROOMS
# =========================================================
@app.route("/rooms")
def rooms():
    cursor = get_cursor()
    try:
        cursor.execute(
            """
            SELECT r.Room_ID, r.Room_Number, rt.Type_Name, r.Room_Price,
                   r.Room_Availability,
                   COALESCE(GROUP_CONCAT(DISTINCT a.Amenity_Name
                       ORDER BY a.Amenity_Name SEPARATOR ', '), 'No amenities listed') AS Amenities
            FROM ROOM r
            JOIN ROOM_TYPE rt ON r.RoomType_ID = rt.RoomType_ID
            LEFT JOIN ROOM_AMENITY ra ON r.Room_ID = ra.Room_ID
            LEFT JOIN AMENITY a ON ra.Amenity_ID = a.Amenity_ID
            GROUP BY r.Room_ID, r.Room_Number, rt.Type_Name,
                     r.Room_Price, r.Room_Availability
            ORDER BY r.Room_Number
            """
        )
        rooms_data = cursor.fetchall()
    finally:
        cursor.close()

    return render_template("rooms.html", rooms=rooms_data)


# =========================================================
# BOOKING
# =========================================================
@app.route("/booking", methods=["GET", "POST"])
def booking():
    cursor = get_cursor()
    try:
        if request.method == "GET":
            room_id = request.args.get("room_id")
            if not room_id:
                return "Please select a room first.", 400

            cursor.execute(
                """SELECT Room_ID, Room_Number, Room_Type, Room_Price, Room_Availability
                   FROM ROOM WHERE Room_ID = %s""",
                (room_id,),
            )
            room = cursor.fetchone()
            if not room:
                return "Room not found.", 404
            if room[4] != "Available":
                return "Sorry, this room is not available.", 409
            return render_template("booking.html", room=room)

        room_id = request.form.get("room_id")
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        check_in = request.form.get("check_in")
        check_out = request.form.get("check_out")
        guests_text = request.form.get("number_of_guests")
        special_requests = (request.form.get("special_requests") or "").strip()

        if not all([room_id, full_name, email, phone, check_in, check_out, guests_text]):
            return "Please fill all required fields.", 400

        try:
            check_in_date = datetime.strptime(check_in, "%Y-%m-%d").date()
            check_out_date = datetime.strptime(check_out, "%Y-%m-%d").date()
            number_of_guests = int(guests_text)
        except (ValueError, TypeError):
            return "Please enter valid dates and number of guests.", 400

        if check_out_date <= check_in_date:
            if check_out_date <= check_in_date:
               return render_template(
                "booking_error.html",
                message="Check-out date must be after check-in date.",
                room_id=room_id
            ), 400
        if number_of_guests < 1:
            return "Number of guests must be at least 1.", 400

        cursor.execute(
            """SELECT Room_ID, Room_Price, Room_Availability
               FROM ROOM WHERE Room_ID = %s FOR UPDATE""",
            (room_id,),
        )
        room = cursor.fetchone()
        if not room:
            return "Room not found.", 404
        if room[2] != "Available":
            return "Sorry, this room is not available.", 409

        room_price = float(room[1])
        number_of_nights = (check_out_date - check_in_date).days
        total_amount = room_price * number_of_nights

        cursor.execute("SELECT Customer_ID FROM CUSTOMER WHERE Email = %s LIMIT 1", (email,))
        customer = cursor.fetchone()
        if customer:
            customer_id = customer[0]
            cursor.execute(
                "SELECT 1 FROM CUSTOMER_PHONE WHERE Customer_ID = %s AND Phone_No = %s",
                (customer_id, phone),
            )
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO CUSTOMER_PHONE (Customer_ID, Phone_No) VALUES (%s, %s)",
                    (customer_id, phone),
                )
        else:
            cursor.execute(
                "INSERT INTO CUSTOMER (Full_Name, Email) VALUES (%s, %s)",
                (full_name, email),
            )
            customer_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO CUSTOMER_PHONE (Customer_ID, Phone_No) VALUES (%s, %s)",
                (customer_id, phone),
            )

        # A new reservation is Pending until payment is recorded successfully.
        cursor.execute(
            """INSERT INTO RESERVATION
               (Customer_ID, Room_ID, Booking_Date, Check_In_Date, Check_Out_Date,
                Number_of_Guests, Booking_Status, Special_Requests, Total_Amount)
               VALUES (%s, %s, CURDATE(), %s, %s, %s, %s, %s, %s)""",
            (customer_id, room_id, check_in, check_out, number_of_guests,
             "Pending", special_requests, total_amount),
        )
        reservation_id = cursor.lastrowid

        # The current schema uses a single room status, not date-specific availability.
        # Mark the room booked while payment is pending to prevent a second booking.
        cursor.execute(
            "UPDATE ROOM SET Room_Availability = 'Booked' WHERE Room_ID = %s",
            (room_id,),
        )
        db.commit()
    except Error:
        db.rollback()
        raise
    finally:
        cursor.close()

    return redirect(url_for("payment", reservation_id=reservation_id))


# =========================================================
# PAYMENT
# =========================================================
@app.route("/payment", methods=["GET", "POST"])
def payment():
    cursor = get_cursor()
    try:
        if request.method == "GET":
            reservation_id = request.args.get("reservation_id")
            if not reservation_id:
                return "Reservation ID is missing.", 400

            cursor.execute(
                """SELECT res.Reservation_ID, c.Full_Name, r.Room_Number,
                          r.Room_Type, res.Check_In_Date, res.Check_Out_Date,
                          res.Number_of_Guests, res.Total_Amount, res.Booking_Status
                   FROM RESERVATION res
                   JOIN CUSTOMER c ON res.Customer_ID = c.Customer_ID
                   JOIN ROOM r ON res.Room_ID = r.Room_ID
                   WHERE res.Reservation_ID = %s""",
                (reservation_id,),
            )
            booking_data = cursor.fetchone()
            if not booking_data:
                return "Reservation not found.", 404
            if booking_data[8] == "Cancelled":
                return "This reservation has been cancelled and cannot be paid for.", 409
            if booking_data[8] == "Confirmed":
                cursor.execute(
                    "SELECT 1 FROM PAYMENT WHERE Reservation_ID = %s AND Payment_Status = 'Paid' LIMIT 1",
                    (reservation_id,),
                )
                if cursor.fetchone():
                    return "Payment has already been completed for this reservation.", 409
            print("BOOKING DATA SENT TO TEMPLATE:", repr(booking_data))
            return render_template("payment.html", booking=booking_data)

        reservation_id = request.form.get("reservation_id")
        payment_method = request.form.get("payment_method")
        if not reservation_id:
            return "Reservation ID is missing.", 400
        if not payment_method:
            return "Please select a payment method.", 400

        cursor.execute(
            """SELECT Total_Amount, Booking_Status, Room_ID
               FROM RESERVATION WHERE Reservation_ID = %s FOR UPDATE""",
            (reservation_id,),
        )
        reservation = cursor.fetchone()
        if not reservation:
            return "Reservation not found.", 404
        amount_paid, booking_status, room_id = reservation
        if booking_status == "Cancelled":
            return "This reservation has been cancelled and cannot be paid for.", 409

        cursor.execute(
            "SELECT Payment_No FROM PAYMENT WHERE Reservation_ID = %s AND Payment_Status = 'Paid' LIMIT 1",
            (reservation_id,),
        )
        if cursor.fetchone():
            return "Payment has already been completed for this reservation.", 409

        cursor.execute(
            "SELECT COALESCE(MAX(Payment_No), 0) + 1 FROM PAYMENT WHERE Reservation_ID = %s",
            (reservation_id,),
        )
        payment_no = cursor.fetchone()[0]

        cursor.execute(
            """INSERT INTO PAYMENT
               (Reservation_ID, Payment_No, Payment_Date, Payment_Method, Amount_Paid, Payment_Status)
               VALUES (%s, %s, CURDATE(), %s, %s, %s)""",
            (reservation_id, payment_no, payment_method, amount_paid, "Paid"),
        )
        cursor.execute(
            "UPDATE ROOM SET Room_Availability = 'Booked' WHERE Room_ID = %s",
            (room_id,),
        )
        cursor.execute(
            "UPDATE RESERVATION SET Booking_Status = 'Confirmed' WHERE Reservation_ID = %s",
            (reservation_id,),
        )
        db.commit()
    except Error:
        db.rollback()
        raise
    finally:
        cursor.close()

    print("PAYMENT SUCCESSFUL | Reservation:", reservation_id,
          "| Payment No:", payment_no, "| Amount:", amount_paid,
          "| Method:", payment_method)
    return render_template(
        "payment_success.html",
        reservation_id=reservation_id,
        amount_paid=amount_paid,
        payment_method=payment_method,
    )


if __name__ == "__main__":
    app.run(debug=True)
