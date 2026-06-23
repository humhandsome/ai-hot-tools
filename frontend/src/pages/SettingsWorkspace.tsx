import { FormEvent } from "react";
import { useSettings } from "../api/hooks";
import { fetchApi } from "../api/client";
import { translateStatus } from "../utils";

export function SettingsWorkspace() {
  const settings = useSettings();
  const settingsData = settings.data?.data;

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const collectionSchedules = (settingsData?.collection_schedules ?? []).map((schedule) => ({
      source_id: schedule.source_id,
      enabled: form.get(`collection_enabled_${schedule.source_id}`) === "on",
      run_at: String(form.get(`collection_run_at_${schedule.source_id}`) ?? schedule.run_at)
    }));
    await fetchApi("/api/v1/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        briefing_window_hours: Number(form.get("briefing_window_hours")),
        research_model_id: String(form.get("research_model_id") ?? ""),
        deep_dive_provider: String(form.get("deep_dive_provider") ?? "fixture"),
        deep_dive_model_id: String(form.get("deep_dive_model_id") ?? ""),
        brief_min_evidence_strength: Number(form.get("brief_min_evidence_strength")),
        brief_min_practical_impact: Number(form.get("brief_min_practical_impact")),
        collection_schedules: collectionSchedules,
        brief_schedule: {
          enabled: form.get("brief_schedule_enabled") === "on",
          run_at: String(form.get("brief_schedule_run_at") ?? "09:30")
        },
        github_search_auto_research: form.get("github_search_auto_research") === "on",
        deepseek_secret_reference: String(form.get("deepseek_secret_reference") ?? "")
      })
    });
    await settings.refetch();
  }

  return (
    <section className="workspace-panel settings-panel" style={{ display: "block" }}>
      <h2>系统设置</h2>
      {settingsData ? (
        <form onSubmit={saveSettings}>
          <label>
            简报时间窗口
            <input name="briefing_window_hours" defaultValue={settingsData.briefing_window_hours} />
          </label>
          <label>
            研究模型
            <input name="research_model_id" defaultValue={settingsData.research_model_id} />
          </label>
          <label>
            深度研判提供方
            <select name="deep_dive_provider" defaultValue={settingsData.deep_dive_provider}>
              <option value="fixture">本地 Fixture</option>
              <option value="deepseek">DeepSeek</option>
            </select>
          </label>
          <label>
            深度研判模型
            <input name="deep_dive_model_id" defaultValue={settingsData.deep_dive_model_id} />
          </label>
          <label>
            最低证据强度
            <input name="brief_min_evidence_strength" defaultValue={settingsData.brief_min_evidence_strength} />
          </label>
          <label>
            最低实际影响
            <input name="brief_min_practical_impact" defaultValue={settingsData.brief_min_practical_impact} />
          </label>
          <label>
            DeepSeek 密钥引用
            <input name="deepseek_secret_reference" defaultValue={settingsData.required_secrets[0]?.reference_name ?? ""} />
          </label>
          {settingsData.required_secrets.map((secret) => (
            <p key={secret.name}>{`${secret.name}: ${translateStatus(secret.status)}`}</p>
          ))}
          {settingsData.collection_schedules.map((schedule) => (
            <div key={schedule.source_id}>
              <label>
                <input
                  type="checkbox"
                  name={`collection_enabled_${schedule.source_id}`}
                  defaultChecked={schedule.enabled}
                />
                {`采集计划 ${schedule.source_id}`}
              </label>
              <input
                name={`collection_run_at_${schedule.source_id}`}
                defaultValue={schedule.run_at}
              />
            </div>
          ))}
          <label>
            <input
              type="checkbox"
              name="github_search_auto_research"
              defaultChecked={settingsData.github_search_auto_research}
            />
            GitHub 搜索结果自动逐仓库研究
          </label>
          <p>开启后，每个新增或发生变化的 GitHub 仓库都会创建独立主题，并分别调用研究模型生成摘要。</p>
          <label>
            <input
              type="checkbox"
              name="brief_schedule_enabled"
              defaultChecked={settingsData.brief_schedule.enabled}
            />
            启用简报计划
          </label>
          <label>
            简报计划时间
            <input
              name="brief_schedule_run_at"
              defaultValue={settingsData.brief_schedule.run_at}
            />
          </label>
          <button className="primary-button" type="submit">保存设置</button>
        </form>
      ) : null}
    </section>
  );
}
