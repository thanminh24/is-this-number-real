import { useState } from "react";
import { CaseRow } from "./case-row";
import { Desk, EmptyDesk, type Area } from "./desk";
import { LiveDesk } from "./live-desk";
import { SavedRunDesk } from "./saved-run-desk";
import type { LiveRun } from "./use-live-run";
import { useRunList, useSavedRun } from "./use-runs";

type Props = { isAsking: boolean; name: string; live: LiveRun };

export function CasesPage({ isAsking, name, live }: Props) {
  const [area, setArea] = useState<Area>("work");
  const list = useRunList("examples");
  const cases = list?.value ?? [];
  const isNew = isAsking || (!name && list?.value?.length === 0);
  const chosen = isNew ? "" : name || cases[0]?.name || "";
  const saved = useSavedRun("examples", chosen);
  const showWork = () => setArea("work");
  const problem = list?.problem ?? saved?.problem;

  function openArea() {
    if (isNew) return <LiveDesk live={live} onArea={setArea} />;
    if (saved?.value) return <SavedRunDesk key={chosen} run={saved.value} playsAtOnce onArea={setArea} />;
    return <EmptyDesk>{problem ? <p role="alert" className="problem">{problem}</p> : <p className="muted">Loading</p>}</EmptyDesk>;
  }

  return (
    <Desk
      area={area}
      onArea={setArea}
      list={
        <>
          <a className="new-question" href="#ask" aria-current={isNew || undefined} onClick={showWork}>
            New question {live.isWorking && <span className="running">Running</span>}
          </a>
          <h2>Saved cases</h2>
          {list?.value?.length === 0 && <p className="muted list-note">No saved cases yet.</p>}
          <div className="scroll">
            {cases.map((item) => (
              <CaseRow
                key={item.name}
                run={item}
                page="cases"
                note={`${Math.round(item.seconds)} s`}
                isOpen={item.name === chosen}
                onOpen={showWork}
              />
            ))}
          </div>
        </>
      }
    >
      {openArea()}
    </Desk>
  );
}
