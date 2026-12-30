import { useState, type FormEvent } from "react";
import { describeError, load, type FoundTable, type Upload } from "../api";
import { plain } from "../words";

type Props = { found: FoundTable; onReady: (upload: Upload) => void; onCancel: () => void };

export function TableSetup({ found, onReady, onCancel }: Props) {
  const dates = found.columns.filter((column) => column.kind === "date");
  const amounts = found.columns.filter((column) => column.kind === "number");
  const [name, setName] = useState(found.file_name.replace(/\.\w+$/, ""));
  const [date, setDate] = useState(dates[0]?.name ?? "");
  const [amount, setAmount] = useState("");
  const orders = dates.find((column) => column.name === date)?.date_orders ?? [];
  const [order, setOrder] = useState("");
  const chosenOrder = orders.length === 1 ? orders[0] : order;
  const [isSending, setIsSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  function finish(event: FormEvent) {
    event.preventDefault();
    setIsSending(true);
    load<Upload>(`/api/uploads/${found.upload_id}/setup`, { name, date, date_order: chosenOrder, amount })
      .then(onReady)
      .catch((error) => {
        setProblem(describeError(error));
        setIsSending(false);
      });
  }

  if (dates.length === 0 || amounts.length === 0) {
    return (
      <section className="table-setup">
        <p role="alert" className="problem">
          {found.file_name} needs a column with dates and a column with numbers in every row.
        </p>
        <button type="button" onClick={onCancel}>Close</button>
      </section>
    );
  }
  return (
    <form className="table-setup" onSubmit={finish}>
      <p><strong>{found.file_name}</strong> <span className="muted">{found.row_count.toLocaleString("en")} rows</span></p>
      <Sample found={found} />
      <div className="setup-fields">
        <label>Name<input value={name} maxLength={80} required onChange={(event) => setName(event.target.value)} /></label>
        <Pick label="Date column" value={date} names={dates.map((column) => column.name)} onPick={setDate} />
        {orders.length > 1 && <Pick label="Order of the date" value={order} names={orders} onPick={setOrder} />}
        <Pick label="Amount column" value={amount} names={amounts.map((column) => column.name)} onPick={setAmount} />
      </div>
      {problem && <p role="alert" className="problem">{problem}</p>}
      <p className="muted">The tables stay on this computer. Query results and notes the agents read are sent to NVIDIA's model.</p>
      <div className="setup-actions">
        <button type="submit" className="primary" disabled={isSending || !chosenOrder || !amount}>{isSending ? "Loading" : "Use this data"}</button>
        <button type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

function Pick({ label, value, names, onPick }: { label: string; value: string; names: string[]; onPick: (name: string) => void }) {
  return (
    <label>
      {label}
      <select value={value} onChange={(event) => onPick(event.target.value)}>
        <option value="" disabled>Choose</option>
        {names.map((name) => <option key={name} value={name}>{plain(name.replace(/-/g, ", "))}</option>)}
      </select>
    </label>
  );
}

function Sample({ found }: { found: FoundTable }) {
  return (
    <div className="table-box" tabIndex={0} role="region" aria-label="First rows">
      <table>
        <thead><tr>{found.columns.map((column) => <th key={column.name}>{column.name}</th>)}</tr></thead>
        <tbody>
          {found.sample.map((row, index) => <tr key={index}>{row.map((cell, place) => <td key={place}>{cell}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}
