-- stored procedure ของ readiness probe
-- ไม่รับ parameter คืนหนึ่งแถว พิสูจน์ว่าเรียก proc ได้จริง ไม่ใช่แค่ต่อ DB ติด
-- CREATE OR ALTER ทำให้รันซ้ำได้ และแก้ไฟล์นี้แล้วรีสตาร์ทแอป proc อัปเดตตามทันที
-- ห้ามใส่ GO ในไฟล์นี้ GO เป็นตัวคั่น batch ของ sqlcmd ไม่ใช่คำสั่ง T-SQL ตัว driver ไม่รู้จัก
CREATE OR ALTER PROCEDURE dbo.HEALTH_CHECK_Q
AS
BEGIN
    -- กัน rowcount ปนมาเป็น result set แรก ทำให้ฝั่ง driver อ่านแถวจริงไม่เจอ
    SET NOCOUNT ON;

    SELECT
        SYSUTCDATETIME() AS server_time,
        DB_NAME()        AS db_name;
END
