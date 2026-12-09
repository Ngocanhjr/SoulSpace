import {useSearchParams} from "react-router-dom";
import ListPost from "../../Components/ListPost/ListPost";
import {topicNames} from "../../config/topics";

export default function HomePage() {
  const [params, setParams] = useSearchParams();
  const topic = Object.hasOwn(topicNames, params.get("topic")) ? params.get("topic") : "";
  const sourceUrl = "/api/v1/soulspaces" + (topic ? "?topic=" + topic : "");
  function filter(value) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (value) next.set("topic", value);
      else next.delete("topic");
      return next;
    });
  }
  return (
    <ListPost paginated sourceUrl={sourceUrl}>
      <label className="mb-3 flex flex-wrap items-center gap-3 border-b pb-3 text-sm font-medium">
        Chủ đề
        <select className="rounded-md border bg-white px-3 py-2" value={topic} onChange={event => filter(event.target.value)}>
          <option value="">Tất cả bài đăng</option>
          {Object.entries(topicNames).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </select>
      </label>
    </ListPost>
  );
}
