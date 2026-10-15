
USE hotel_reservation;

-- 1. Display rooms with their types
SELECT r.Room_ID, r.Room_Number, rt.Type_Name,
       r.Room_Price, r.Room_Availability
FROM room r
JOIN room_type rt
    ON r.RoomType_ID = rt.RoomType_ID;

-- 2. Count reservations by status
SELECT Booking_Status, COUNT(*) AS Total_Reservations
FROM reservation
GROUP BY Booking_Status;

-- 3. Calculate recorded payment totals by status
SELECT Payment_Status, SUM(Amount_Paid) AS Total_Amount
FROM payment
GROUP BY Payment_Status;
