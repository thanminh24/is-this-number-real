import { describeError, removeUpload, type Upload } from "../api";
import { countOf } from "../words";

type Props = {
  uploads: Upload[];
  uploadId: string;
  onChoose: (uploadId: string) => void;
  onUploads: (uploads: Upload[]) => void;
  onProblem: (problem: string | null) => void;
};

export function DataChoice({ uploads, uploadId, onChoose, onUploads, onProblem }: Props) {
  const chosen = uploads.find((upload) => upload.upload_id === uploadId);

  function remove(upload: Upload) {
    if (!window.confirm(`Remove "${upload.name}" and its notes from this computer?`)) return;
    removeUpload(upload.upload_id)
      .then((left) => {
        onUploads(left);
        onChoose("");
      })
      .catch((error) => onProblem(describeError(error)));
  }

  return (
    <>
      <select aria-label="Data" value={uploadId} onChange={(event) => onChoose(event.target.value)}>
        <option value="">Iowa sales (example)</option>
        {uploads.map((upload) => <option key={upload.upload_id} value={upload.upload_id}>{upload.name}</option>)}
      </select>
      {chosen && (
        <span className="muted chosen-data" title={chosen.notes.join("\n")}>
          {countOf(chosen.notes.length, "note", "notes")}
          <button type="button" className="link" onClick={() => remove(chosen)}>Remove data</button>
        </span>
      )}
    </>
  );
}
