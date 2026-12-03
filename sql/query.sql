SELECT Onum, Amt, Odate, Cnum, Snum
FROM Orders
WHERE Amt = 0 OR Amt IS NULL
ORDER BY Onum;

