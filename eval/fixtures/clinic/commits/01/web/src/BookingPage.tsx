import { useState } from "react";
import { bookVisit, PRICES } from "./booking";

export function BookingPage({ petId }: { petId: string }) {
  const [visitType, setVisitType] = useState("checkup");
  const [startsAt, setStartsAt] = useState("");
  const [done, setDone] = useState(false);

  async function submit() {
    await bookVisit(petId, visitType, startsAt, PRICES[visitType]);
    setDone(true);
  }

  if (done) return <p>Booked! See you soon.</p>;
  return (
    <form onSubmit={(e) => { e.preventDefault(); submit(); }}>
      <select value={visitType} onChange={(e) => setVisitType(e.target.value)}>
        {Object.entries(PRICES).map(([code, cents]) => (
          <option key={code} value={code}>{code} — ${(cents / 100).toFixed(2)}</option>
        ))}
      </select>
      <input type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} />
      <button type="submit">Book</button>
    </form>
  );
}
