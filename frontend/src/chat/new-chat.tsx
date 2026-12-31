import { useState } from "react";
import { removeUpload, type FoundTable, type Upload } from "../api";
import { useRunList } from "../use-runs";
import { plain } from "../words";
import { Composer } from "./composer";
import { TableSetup } from "./table-setup";

const EXAMPLES = [
  "Give me an overview of the sales data",
  "Which ten products sold the most in 2025?",
  "Why did total sales change in the week of Monday 17 November 2025?",
];

type Props = { uploads: Upload[]; onUploads: (uploads: Upload[]) => void; onStart: () => void };

export function NewChat({ uploads, onUploads, onStart }: Props) {
  const [text, setText] = useState("");
  const [uploadId, setUploadId] = useState("");
  const [found, setFound] = useState<FoundTable | null>(null);

  function keep(upload: Upload) {
    onUploads([upload, ...uploads.filter((item) => item.upload_id !== upload.upload_id)]);
    setUploadId(upload.upload_id);
    setFound(null);
  }

  function cancel(table: FoundTable) {
    setFound(null);
    removeUpload(table.upload_id).catch(() => undefined);
  }

  return (
    <div className="new-page">
      <h1>What do you want to know?</h1>
      {found && <TableSetup key={found.upload_id} found={found} onReady={keep} onCancel={() => cancel(found)} />}
      <Composer
        text={text}
        onText={setText}
        uploads={uploads}
        uploadId={uploadId}
        onChoose={setUploadId}
        onTable={setFound}
        onUpload={keep}
        onUploads={onUploads}
        onStart={onStart}
      />
      {!uploadId && !found && (
        <ul className="suggestions">
          {EXAMPLES.map((example) => (
            <li key={example}><button type="button" onClick={() => setText(example)}>{example}</button></li>
          ))}
        </ul>
      )}
      {!found && <WatchExamples />}
    </div>
  );
}

/** Finished cases that play back how the team worked. */
function WatchExamples() {
  const examples = useRunList("examples")?.value ?? [];
  if (examples.length === 0) return null;
  return (
    <section className="watch-examples">
      <h2>Watch an example</h2>
      <ul>
        {examples.map((run) => (
          <li key={run.name}><a href={`#example/${run.name}`} title={run.question}>{plain(run.title)}</a></li>
        ))}
      </ul>
    </section>
  );
}
