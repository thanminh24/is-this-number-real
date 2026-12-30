import { useEffect, useState } from "react";

export type Route = { page: string; name: string };

function readRoute(): Route {
  const [page, ...rest] = window.location.hash.slice(1).split("/");
  return { page, name: rest.join("/") };
}

export function useRoute(): Route {
  const [route, setRoute] = useState(readRoute);
  useEffect(() => {
    const update = () => setRoute(readRoute());
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  return route;
}
