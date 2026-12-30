import { useRef, useState, type ChangeEvent } from "react";
import { describeError, sendFile, type FoundTable, type Upload } from "../api";

const TABLE_FILES = ".csv,.tsv,.xlsx";
const NOTE_FILES = ".md,.txt,.pdf";
const isTable = (file: File) => /\.(csv|tsv|xlsx)$/i.test(file.name);

type Props = {
  uploadId: string;
  onTable: (found: FoundTable) => void;
  onUpload: (upload: Upload) => void;
  onProblem: (problem: string | null) => void;
};

export function AttachButton({ uploadId, onTable, onUpload, onProblem }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [isBusy, setIsBusy] = useState(false);

  async function attach(event: ChangeEvent<HTMLInputElement>) {
    const files = [...(event.target.files ?? [])];
    event.target.value = "";
    onProblem(null);
    setIsBusy(true);
    try {
      for (const file of files) await attachOne(file);
    } catch (error) {
      onProblem(describeError(error));
    } finally {
      setIsBusy(false);
    }
  }

  async function attachOne(file: File) {
    if (isTable(file)) return onTable(await sendFile<FoundTable>("/api/uploads", file));
    if (!uploadId) throw new Error("Add your data first. Notes belong to the data you uploaded.");
    onUpload(await sendFile<Upload>(`/api/uploads/${uploadId}/notes`, file));
  }

  return (
    <>
      <button
        type="button"
        className="attach"
        title="Add a CSV or Excel file, or notes about your data"
        disabled={isBusy}
        onClick={() => input.current?.click()}
      >
        {isBusy ? "Reading" : "+ Add files"}
      </button>
      <input ref={input} type="file" hidden multiple accept={`${TABLE_FILES},${NOTE_FILES}`} onChange={attach} />
    </>
  );
}
