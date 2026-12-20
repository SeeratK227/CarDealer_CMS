-- Run this whole file once in MySQL (Workbench or command line)
DROP DATABASE IF EXISTS car_dealer;
CREATE DATABASE car_dealer;
USE car_dealer;

CREATE TABLE CUSTOMER (
  CustomerID INT AUTO_INCREMENT PRIMARY KEY,
  FirstName VARCHAR(50) NOT NULL,
  LastName  VARCHAR(50) NOT NULL,
  Street VARCHAR(100), City VARCHAR(50), State VARCHAR(2), Zip VARCHAR(10),
  Email VARCHAR(100),
  DeletedAt DATETIME NULL -- NULL = active; a date = in the Trash
);
CREATE TABLE CUSTOMER_PHONE (
  CustomerID INT NOT NULL,
  Phone VARCHAR(20) NOT NULL,
  PRIMARY KEY (CustomerID, Phone),
  FOREIGN KEY (CustomerID) REFERENCES CUSTOMER(CustomerID) ON DELETE CASCADE
);
CREATE TABLE CAR_TYPE (
  CarTypeID INT AUTO_INCREMENT PRIMARY KEY,
  Make VARCHAR(50) NOT NULL,
  Model VARCHAR(50) NOT NULL,
  `Year` INT NOT NULL
);
CREATE TABLE CAR (
  VIN VARCHAR(17) PRIMARY KEY,
  Color VARCHAR(30),
  CarTypeID INT NOT NULL,
  FOREIGN KEY (CarTypeID) REFERENCES CAR_TYPE(CarTypeID)
);
CREATE TABLE SALE (
  SaleID INT AUTO_INCREMENT PRIMARY KEY,
  SaleDate DATE NOT NULL,
  SoldPrice DECIMAL(10,2) NOT NULL,
  DealerCost DECIMAL(10,2) NOT NULL,
  CustomerID INT NOT NULL,
  VIN VARCHAR(17) NOT NULL UNIQUE,
  FOREIGN KEY (CustomerID) REFERENCES CUSTOMER(CustomerID),
  FOREIGN KEY (VIN) REFERENCES CAR(VIN)
);
CREATE TABLE SERVICE_PACKAGE (
  PackageID INT AUTO_INCREMENT PRIMARY KEY,
  PackageName VARCHAR(60) NOT NULL,
  CarAge INT NOT NULL
);
CREATE TABLE TASK (
  TaskID INT AUTO_INCREMENT PRIMARY KEY,
  Description VARCHAR(100) NOT NULL,
  LaborHours DECIMAL(5,2) NOT NULL
);
CREATE TABLE DIAGNOSTIC_TEST (
  TaskID INT PRIMARY KEY,
  FOREIGN KEY (TaskID) REFERENCES TASK(TaskID) ON DELETE CASCADE
);
CREATE TABLE PART (
  PartNo VARCHAR(20) PRIMARY KEY,
  PartName VARCHAR(60) NOT NULL,
  UnitPrice DECIMAL(10,2) NOT NULL
);
CREATE TABLE PART_REPLACEMENT (
  TaskID INT PRIMARY KEY,
  PartNo VARCHAR(20) NOT NULL,
  FOREIGN KEY (TaskID) REFERENCES TASK(TaskID) ON DELETE CASCADE,
  FOREIGN KEY (PartNo) REFERENCES PART(PartNo)
);
CREATE TABLE PACKAGE_TASK (
  PackageID INT NOT NULL,
  TaskID INT NOT NULL,
  Quantity INT NOT NULL DEFAULT 1,
  PRIMARY KEY (PackageID, TaskID),
  FOREIGN KEY (PackageID) REFERENCES SERVICE_PACKAGE(PackageID) ON DELETE CASCADE,
  FOREIGN KEY (TaskID) REFERENCES TASK(TaskID)
);
CREATE TABLE APPOINTMENT (
  ApptID INT AUTO_INCREMENT PRIMARY KEY,
  ScheduledDateTime DATETIME NOT NULL,
  DropOffTime DATETIME NULL,
  PickUpTime DATETIME NULL,
  CustomerID INT NOT NULL,
  VIN VARCHAR(17) NOT NULL,
  PackageID INT NOT NULL,
  FOREIGN KEY (CustomerID) REFERENCES CUSTOMER(CustomerID),
  FOREIGN KEY (VIN) REFERENCES CAR(VIN),
  FOREIGN KEY (PackageID) REFERENCES SERVICE_PACKAGE(PackageID)
);
CREATE TABLE SERVICE_LINE (
  ApptID INT NOT NULL,
  LineNo INT NOT NULL,
  TaskID INT NOT NULL,
  Quantity INT NOT NULL DEFAULT 1,
  ActualLaborHours DECIMAL(5,2) NOT NULL,
  LaborRate DECIMAL(8,2) NOT NULL,
  PartCharge DECIMAL(10,2) NOT NULL DEFAULT 0,
  IsAddOn BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (ApptID, LineNo),
  FOREIGN KEY (ApptID) REFERENCES APPOINTMENT(ApptID) ON DELETE CASCADE,
  FOREIGN KEY (TaskID) REFERENCES TASK(TaskID)
);

-- ---------- Sample data (from the teammate's CSV files) ----------

INSERT INTO CUSTOMER (CustomerID, FirstName, LastName, Street, City, State, Zip, Email) VALUES
  (1, 'John', 'Smith', '123 Main Street', 'Newark', 'NJ', '07102', 'john.smith@example.com'),
  (2, 'Sarah', 'Johnson', '45 Oak Avenue', 'Jersey City', 'NJ', '07302', 'sarah.j@example.com'),
  (3, 'Michael', 'Brown', '78 Park Road', 'Edison', 'NJ', '08817', 'michael.b@example.com'),
  (4, 'Emily', 'Davis', '90 Lake Street', 'Elizabeth', 'NJ', '07201', 'emily.d@example.com'),
  (5, 'David', 'Wilson', '56 Hill Avenue', 'Woodbridge', 'NJ', '07095', 'david.w@example.com');

INSERT INTO CUSTOMER_PHONE (CustomerID, Phone) VALUES
  (1, '9735550101'),
  (2, '2015550102'),
  (3, '7325550103'),
  (4, '9085550104'),
  (5, '8485550105');

INSERT INTO CAR_TYPE (CarTypeID, Make, Model, `Year`) VALUES
  (1, 'Toyota', 'Camry', 2023),
  (2, 'Honda', 'Civic', 2024),
  (3, 'Ford', 'F-150', 2022),
  (4, 'Tesla', 'Model 3', 2024),
  (5, 'BMW', '330i', 2023);

INSERT INTO CAR (VIN, Color, CarTypeID) VALUES
  ('1ABCD2345EF678901', 'White', 1),
  ('2BCDE3456FG789012', 'Black', 2),
  ('3CDEF4567GH890123', 'Blue', 3),
  ('4DEFG5678HJ901234', 'Red', 4),
  ('5EFGH6789JK012345', 'Silver', 5);

INSERT INTO SALE (SaleID, SaleDate, SoldPrice, DealerCost, CustomerID, VIN) VALUES
  (1, '2026-01-10', 28000, 23000, 1, '1ABCD2345EF678901'),
  (2, '2026-01-15', 26000, 21000, 2, '2BCDE3456FG789012'),
  (3, '2026-02-05', 38000, 32000, 3, '3CDEF4567GH890123'),
  (4, '2026-02-12', 42000, 36000, 4, '4DEFG5678HJ901234'),
  (5, '2026-03-01', 40000, 34000, 5, '5EFGH6789JK012345');

INSERT INTO SERVICE_PACKAGE (PackageID, PackageName, CarAge) VALUES
  (1, 'Basic Maintenance', 1),
  (2, 'Standard Maintenance', 3),
  (3, 'Premium Maintenance', 5);

INSERT INTO TASK (TaskID, Description, LaborHours) VALUES
  (1, 'Oil Change', 0.5),
  (2, 'Tire Rotation', 0.5),
  (3, 'Brake Inspection', 0.75),
  (4, 'Engine Diagnostic', 1),
  (5, 'Battery Replacement', 0.75);

INSERT INTO DIAGNOSTIC_TEST (TaskID) VALUES
  (3),
  (4);

INSERT INTO PART (PartNo, PartName, UnitPrice) VALUES
  ('P1', 'Oil Change', 35),
  ('P2', 'Tire Rotation', 15),
  ('P5', 'Battery Replacement', 120);

INSERT INTO PART_REPLACEMENT (TaskID, PartNo) VALUES
  (1, 'P1'),
  (2, 'P2'),
  (5, 'P5');

INSERT INTO PACKAGE_TASK (PackageID, TaskID, Quantity) VALUES
  (1, 1, 1),
  (1, 2, 1),
  (2, 1, 1),
  (2, 2, 1),
  (2, 3, 1),
  (3, 1, 1),
  (3, 2, 1),
  (3, 3, 1),
  (3, 4, 1),
  (3, 5, 1);

INSERT INTO APPOINTMENT (ApptID, ScheduledDateTime, DropOffTime, PickUpTime, CustomerID, VIN, PackageID) VALUES
  (1, '2026-04-10 09:00:00', '2026-04-10 08:55:00', '2026-04-10 10:00:00', 1, '1ABCD2345EF678901', 1),
  (2, '2026-04-12 10:00:00', '2026-04-12 09:50:00', '2026-04-12 11:40:00', 2, '2BCDE3456FG789012', 2),
  (3, '2026-04-15 13:00:00', '2026-04-15 12:55:00', '2026-04-15 16:30:00', 3, '3CDEF4567GH890123', 3);

INSERT INTO SERVICE_LINE (ApptID, LineNo, TaskID, Quantity, ActualLaborHours, LaborRate, PartCharge, IsAddOn) VALUES
  (1, 1, 1, 1, 0.5, 80, 35, 0),
  (1, 2, 2, 1, 0.5, 80, 15, 0),
  (2, 1, 1, 1, 0.5, 80, 35, 0),
  (2, 2, 2, 1, 0.5, 80, 15, 0),
  (2, 3, 3, 1, 0.75, 80, 25, 0),
  (3, 1, 1, 1, 0.5, 80, 35, 0),
  (3, 2, 2, 1, 0.5, 80, 15, 0),
  (3, 3, 3, 1, 0.75, 80, 25, 0),
  (3, 4, 4, 1, 1, 80, 50, 0),
  (3, 5, 5, 1, 0.75, 80, 120, 0);
