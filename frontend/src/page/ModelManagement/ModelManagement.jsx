import {useEffect, useState} from "react";
import {Button} from "../../Components/ui/button";
import {Textarea} from "../../Components/ui/textarea";
import {api, apiErrorMessage} from "../../config/api";
import {topicNames} from "../../config/topics";
import {formatDateTime} from "../../lib/time";
import styles from "./ModelManagement.module.css";

const prefix = "/api/v1/admin/topic-classification";
const modelStates = {
  NOT_INSTALLED: "Chưa cài đặt", AVAILABLE: "Sẵn sàng", LOADING: "Đang nạp",
  ACTIVE: "Đang hoạt động", ERROR: "Lỗi",
};
const jobStates = {
  PENDING: "Đang chờ", PROCESSING: "Đang xử lý", COMPLETED: "Hoàn thành",
  FAILED: "Thất bại", SKIPPED: "Bỏ qua",
};
const canApply = model => ["AVAILABLE", "ACTIVE"].includes(model?.status)
  || (model?.status === "ERROR" && model.artifactsReady === true);
const percent = value => new Intl.NumberFormat("vi-VN", {
  style: "percent", maximumFractionDigits: 2,
}).format(value);

function Predictions({result}) {
  return (
    <div className={styles.results}>
      <p><strong>{result.modelId}</strong> · {result.modelVersion} · {result.inferenceMs.toFixed(1)} ms · Ngưỡng {result.threshold}</p>
      <p>{result.selected.length
        ? "Chủ đề đạt ngưỡng: " + result.selected.map(id => topicNames[id]).join(", ")
        : "Chưa xác định được chủ đề."}</p>
      <dl className={styles.scores}>
        {Object.entries(result.probabilities).map(([id, value]) => (
          <div key={id}>
            <dt>{topicNames[id]}</dt>
            <dd>{percent(value)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export default function ModelManagement() {
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  const [models, setModels] = useState([]);
  const [active, setActive] = useState(null);
  const [jobs, setJobs] = useState(null);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [chosen, setChosen] = useState("");
  const [reclassify, setReclassify] = useState(false);
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [scope, setScope] = useState("UNCLASSIFIED");
  const [blogId, setBlogId] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const paths = ["/models", "/models/active", "/jobs"];
    Promise.allSettled(paths.map(path => api.get(prefix + path, {signal: controller.signal})))
      .then(outcomes => {
        if (controller.signal.aborted) return;
        const failures = {};
        const values = outcomes.map((outcome, index) => {
          if (outcome.status === "fulfilled") return outcome.value.data;
          failures[paths[index]] = apiErrorMessage(outcome.reason, "Không thể tải dữ liệu. Hãy thử Làm mới.");
          return null;
        });
        setModels(values[0] || []);
        setActive(values[1] || null);
        setJobs(values[2]);
        setErrors(failures);
        setLoading(false);
      });
    return () => controller.abort();
  }, [refresh]);

  function reload() {
    setLoading(true);
    setRefresh(current => current + 1);
  }

  async function submit(event, action) {
    event.preventDefault();
    if (busy || loading) return;
    setBusy(action);
    setNotice("");
    setActionError("");
    try {
      if (action === "apply") {
        const {data} = await api.post(prefix + "/models/activate", {modelId: chosen, reclassify});
        setNotice("Đã kích hoạt " + data.name + ".");
        setReclassify(false);
        setChosen("");
        setResult(null);
      } else if (action === "predict") {
        setResult(null);
        const {data} = await api.post(prefix + "/predict", {text});
        setResult(data);
      } else {
        const request = scope === "ONE" ? {scope, blogId: blogId.trim()} : {scope};
        const {data} = await api.post(prefix + "/jobs/reclassify", request);
        setNotice(`Đã đưa ${data.queued} bài đăng vào hàng đợi.`);
      }
    } catch (error) {
      setActionError(apiErrorMessage(error, "Yêu cầu thất bại. Kiểm tra kết nối và thử lại."));
    } finally {
      if (action !== "predict") reload();
      setBusy("");
    }
  }

  const disabled = Boolean(busy) || loading;
  const chosenModel = models.find(model => model.id === chosen);
  const total = jobs && Object.keys(jobStates).reduce((count, key) => count + (jobs[key] ?? 0), 0);
  return (
    <main className={styles.page}>
      <header className={styles.header}>
        <h1>Quản lý model</h1>
        <Button variant="outline" type="button" onClick={reload} disabled={disabled}>Làm mới</Button>
      </header>
      {loading && <p role="status">Đang cập nhật…</p>}
      {notice && <p role="status">{notice}</p>}
      {actionError && <p role="alert">{actionError}</p>}

      <section className={styles.active}>
        <h2>Model đang hoạt động</h2>
        {errors["/models/active"] ? <p role="alert">{errors["/models/active"]}</p> : active ? (
          <>
            <strong className={styles.modelName}>{active.name}</strong>
            <p>{modelStates[active.status]} · Phiên bản {active.version} · Ngưỡng {active.threshold}</p>
            <p>Kích hoạt lúc {formatDateTime(active.activatedAt)} (GMT+7)</p>
          </>
        ) : !loading && <p>Chưa kích hoạt model.</p>}
      </section>

      <section>
        <h2>Danh sách model</h2>
        {errors["/models"] && <p role="alert">{errors["/models"]}</p>}
        <form onSubmit={event => submit(event, "apply")}>
          <fieldset disabled={disabled} className={styles.models}>
            <legend className="sr-only">Chọn model để kích hoạt</legend>
            {models.map(model => (
              <label key={model.id}>
                <input type="radio" name="model" value={model.id} checked={chosen === model.id}
                  disabled={!canApply(model)} onChange={() => setChosen(model.id)} />
                <span>
                  {model.name}{model.version && <small>{model.version}</small>}
                  {["ERROR", "NOT_INSTALLED"].includes(model.status) && model.detail && <small>{model.detail}</small>}
                </span>
                <span className={styles.status}>{modelStates[model.status] || model.status}</span>
              </label>
            ))}
          </fieldset>
          <label className={styles.field}>Phạm vi áp dụng
            <select value={String(reclassify)} onChange={event => setReclassify(event.target.value === "true")} disabled={disabled}>
              <option value="false">Chỉ các lượt phân loại mới</option>
              <option value="true">Phân loại lại cả bài đăng hiện có</option>
            </select>
          </label>
          <Button type="submit" disabled={disabled || !canApply(chosenModel)}>{busy === "apply" ? "Đang kích hoạt…" : "Apply"}</Button>
        </form>
      </section>

      <section>
        <h2>Thử phân loại</h2>
        <form onSubmit={event => submit(event, "predict")}>
          <label className={styles.field}>Văn bản thử nghiệm
            <Textarea required value={text} disabled={disabled} onChange={event => {
              setText(event.target.value);
              setResult(null);
            }} />
          </label>
          <Button type="submit" disabled={disabled || active?.status !== "ACTIVE" || !text.trim()}>
            {busy === "predict" ? "Đang dự đoán…" : "Predict"}
          </Button>
        </form>
        {result && <Predictions result={result} />}
      </section>

      <section>
        <h2>Hàng đợi phân loại</h2>
        {errors["/jobs"] && <p role="alert">{errors["/jobs"]}</p>}
        {jobs && <dl className={styles.counts}>
          <div><dt>Tổng số job</dt><dd>{total}</dd></div>
          {Object.entries(jobStates).map(([key, name]) =>
            <div key={key}><dt>{name}</dt><dd>{jobs[key] ?? 0}</dd></div>
          )}
        </dl>}
        <form onSubmit={event => submit(event, "jobs")}>
          <label className={styles.field}>Chọn bài đăng
            <select value={scope} disabled={disabled} onChange={event => setScope(event.target.value)}>
              <option value="UNCLASSIFIED">Bài chưa có chủ đề</option>
              <option value="ALL">Tất cả bài đủ điều kiện</option>
              <option value="ONE">Một bài theo ID</option>
              <option value="FAILED">Job thất bại</option>
            </select>
          </label>
          {scope === "ONE" && <label className={styles.field}>ID bài đăng (UUID)
            <input type="text" value={blogId} disabled={disabled} required
              pattern="[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}"
              onChange={event => setBlogId(event.target.value)} />
          </label>}
          <Button type="submit" disabled={disabled || !jobs || (scope === "ONE" && !blogId.trim()) || (scope === "FAILED" && !jobs.FAILED)}>
            {busy === "jobs" ? "Đang đưa vào hàng đợi…" : scope === "FAILED" ? "Retry" : "Phân loại lại"}
          </Button>
        </form>
      </section>
    </main>
  );
}
