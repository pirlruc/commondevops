---- MODULE Clock ----
EXTENDS Naturals
VARIABLE hour
Init == hour \in 0..23
Next == hour' = IF hour = 23 THEN 0 ELSE hour + 1
Spec == Init /\ [][Next]_hour
TypeOK == hour \in 0..23
====
