---- MODULE booking_fixed ----
\* DD-demo: đặt phòng họp. Approve kiểm trùng lại trong transaction.
EXTENDS Naturals
CONSTANTS Users, Rooms, Slots
VARIABLES st
vars == <<st>>
Req == Users \X Rooms \X Slots
Status == {"none", "pending", "approved", "rejected", "cancelled"}
Clash(q1, q2) == q1 # q2 /\ q1[2] = q2[2] /\ q1[3] = q2[3]
Taken(q) == \E q2 \in Req : Clash(q, q2) /\ st[q2] = "approved"

Init == st = [q \in Req |-> "none"]
Submit(q)  == st[q] = "none" /\ ~Taken(q) /\ st' = [st EXCEPT ![q] = "pending"]
Approve(q) == st[q] = "pending" /\ ~Taken(q) /\ st' = [st EXCEPT ![q] = "approved"]
Reject(q)  == st[q] = "pending" /\ st' = [st EXCEPT ![q] = "rejected"]
Cancel(q)  == st[q] \in {"pending", "approved"} /\ st' = [st EXCEPT ![q] = "cancelled"]
Done == \A q \in Req : st[q] # "pending" /\ UNCHANGED vars
Next == (\E q \in Req : Submit(q)) \/ (\E q \in Req : Approve(q)) \/ (\E q \in Req : Reject(q))
        \/ (\E q \in Req : Cancel(q)) \/ Done

\* INV-001: một phòng không có hai lượt approved cùng khung giờ
NoDoubleBooking == \A q1, q2 \in Req : ~(Clash(q1, q2) /\ st[q1] = "approved" /\ st[q2] = "approved")
TypeOK == st \in [Req -> Status]
\* trạng thái phải đạt được (.reach.cfg)
Reach_Approved  == ~\E q \in Req : st[q] = "approved"
Reach_Rejected  == ~\E q \in Req : st[q] = "rejected"
Reach_Cancelled == ~\E q \in Req : st[q] = "cancelled"
====
