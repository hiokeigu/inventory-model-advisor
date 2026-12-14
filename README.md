# Inventory Model Advisor

For a side-by-side comparison of the original dashboard and the weekly planning update, see the [version history](CHANGELOG.md).

The DSO 585 dashboard replays 26 weeks of DataCo replenishment decisions. The top of the page shows overall performance and a summary of the selected week. Under **Replenishment plan**, select a SKU to inspect its order and the recorded and simulated outcomes for its arrival week. The table and CSV include both the SKU and product name.

Under **Compare plans A / B**, save the current applied settings as Plan A, edit a business input and click **Apply Changes** for Plan B. Both use Poisson forecasts. The first table compares 26-week results. The selected-week tables show the purchasing budget, order totals and per-SKU changes for that week. Plan A lasts for the current browser session.

**Online dashboard:** [Inventory Model Advisor](https://inventory-model-advisor.streamlit.app/). **Source repository:** [hiokeigu/inventory-model-advisor](https://github.com/hiokeigu/inventory-model-advisor). Deployed from `main`, entrypoint `app.py`, Python 3.14. `http://127.0.0.1:8501` remains local-only. Read [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) for ownership details and [PROJECT_HANDOFF.md](PROJECT_HANDOFF.md) before changing methodology.

## Run locally

Use Python **3.14** (the tested runtime), then open a terminal in this folder:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

On Windows, activate with `.venv\Scripts\Activate.ps1`; use `py -3.14 -m venv .venv` if appropriate. Open the URL printed by Streamlit. Keep the terminal running; Ctrl+C stops the service. If port 8501 is occupied, add `--server.port 8502`.

The simulation runs locally with the included data. Launch from the repository root to load the theme and optional secrets.

## Purchase price, spend and weekly budget

The **Assumptions** dialog explains how the simulation estimates costs from DataCo order history. For each SKU, the app takes the median pre-discount unit price (`Order Item Product Price`) from order lines before its first eligible decision. It applies the study’s 33.18% retail gross margin benchmark from [NYU Stern](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/margin.html), leaving 66.82% as the estimated unit purchase price. That price stays fixed throughout the replay. The SKU details show the estimate beside the order quantity and spend.

Each order uses its quantity times the estimated purchase price. The sum across SKUs is the purchase spend for that order week. The app uses full precision before rounding the displayed figures. The original study combined annual holding rates of 15% and 35% with penalties of 50% and 100% of unit gross profit. The dashboard starts at 15% and 50%, one week of historical average demand in inventory, one week of lead time and a 1.25× purchasing budget.

The sidebar shows the reference for the selected order week. For each eligible item the engine averages recorded units over the preceding four calendar weeks, values them at the estimated unit purchase cost, and sums across items. Missing weeks contribute zero to this budget calculation. The reference changes each week. The selected multiplier applies to each week's own reference. Fixed dollar budgets ignore the reference. Draft amounts preview the cap until you click **Apply Changes**.

## Optional AI Recommendation

The app works without a key. To enable explanations, create a key in the [DeepSeek dashboard](https://platform.deepseek.com/api_keys). Set the server environment variable `DEEPSEEK_API_KEY` or put this block in the ignored local file `.streamlit/secrets.toml` and fill in the value.

```toml
[advisor]
DEEPSEEK_API_KEY = ""
```

Restart Streamlit if creating the secrets file while the server is running. For a deployed app, the owner can enter the same block in [Streamlit Community Cloud Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). Keep keys out of source control, logs and screenshots. Anyone with access to the app can trigger paid requests once a server key is configured. Restrict access for a private demo and monitor account usage. The application limits each running process to six requests per minute and sixty per hour. Restarts reset those counters.

1. Select **Generate Analysis** below the weekly plan or beneath a completed A/B comparison. Apply pending edits first. The app shows the simulated recommendation and business impact while it waits for the risk assessment. The budget usage count covers only weeks when new orders can arrive within the replay.
2. The simulation computes metrics and the app applies the objective before any request. A/B uses Poisson for both plans. A cost or balanced ranking needs matching holding and unfilled-unit cost assumptions. Balanced reports a trade-off when one plan costs less and the other fills more demand. The order week provides context for the full-period choice.
3. On a cache miss the app sends applied settings, aggregate results and the computed decision to [DeepSeek V4 Pro](https://api-docs.deepseek.com/api/create-chat-completion) with [thinking disabled](https://api-docs.deepseek.com/guides/thinking_mode) and [JSON output](https://api-docs.deepseek.com/guides/json_mode). No raw rows, product names or customer records are included. The model explains the risk and picks an allowed test. The app supplies the decision, figures and test criteria. An unsolicited conflicting decision, unsupported test, or invalid risk text triggers the local fallback. Human review remains necessary for qualitative guidance.
4. Read the recommendation, business impact, trade-offs and suggested action. Operating cost combines holding cost and the penalty for unfilled units. Purchase spend draws on the weekly budget. Ending stock is an asset valued at purchase cost. The app shows these separately. Only the two operating cost components offset each other.
5. **Try Suggested Scenario** applies one change to the current plan (Plan B during comparison) and replays 26 weeks locally. DeepSeek can select only a listed test. The app supplies the values for the budget, starting inventory or lead time. Cost rates stay fixed. When comparing different budgets in the same units, the app offers a midpoint if one fits the input precision.
6. Compare the original and trial results for the same forecasting model, even if the top-ranked model changes. In A/B, Plan A stays saved and the trial table compares the previous B with the new B. **Keep scenario** accepts the new inputs. **Restore previous inputs** returns to the previous simulation. Applying manual changes ends the trial. These actions neither call DeepSeek nor place orders.

If no key is configured, the call fails or validation fails, the app shows a labeled rule-based brief with a local test. It never retries automatically. Requests have an eight-second socket timeout and a 384-token output limit. The DeepSeek account must have access to `deepseek-v4-pro`.

Successful responses are reused in the current session for up to 24 requests. This public demo also caches up to 128 validated responses for one hour on the same server, keyed by the complete request including the objective, week, settings, results, prompt and model. The cache excludes credentials and failed attempts. For a live demo, generate the planned scenarios once during rehearsal, then use the same settings. Restarting the server clears its in-memory cache.

## Files to keep together

```text
app.py                         UI, unit controls, cached results, objective selection
recommendations.py             Budget reference, comparison rules and optional explanations
scenarios.py                   Allowed input changes and same-model trial comparisons
engine.py                      Data validation, forecasts, LP and simulation
comparison_table.py            Client-side header sorting and model highlighting
plan_views.py                  Weekly SKU details and Poisson plan comparisons
data/
  demand_dataset_A.csv         Recorded SKU-week demand
  selected_six_model_predictions.csv  Fixed forecasts and selected windows
  dataco_order_fields.csv.gz   Only the five raw DataCo fields actually used
.streamlit/config.toml         Theme (cream/sage)
requirements.txt               Four pinned runtime dependencies
DATA_MANIFEST.json             Dataset hashes and provenance
verify*.py                     Reproducibility and interaction checks
PROJECT_HANDOFF.md             Methodology, ownership and maintenance guide
DEPLOYMENT_STATUS.md           Deployment blockers and handover checklist
VERIFICATION_REPORT.json       Results of release checks
```

The gzip extract preserves all 180,519 raw order rows and their five selected fields; unused customer and contact fields are excluded. The original raw dataset is not required. See the manifest for exact hashes. Confirm the source DataCo redistribution terms before making the data publicly downloadable; no dataset license is invented or granted by this package.

## Verify before shipping

```sh
python verify.py
python verify_ui.py
python verify_replenishment.py
python verify_recommendations.py
python verify_package.py
```

These checks run real LP simulations. Expected defaults: annual holding 15%, stockout penalty 50% of SKU gross profit, current inventory 1× historical demand, lead time 1 week, budget 1.25× reference cost. Poisson Regression has operating cost **$17,734.61**, fill rate **99.024338876%** (displayed 99.02%), ending inventory value **$145,873.51**. Balanced retains both Poisson and the four-week baseline. These values are regression checks, never application result substitutes.

## Transfer to GitHub

1. Create a repository under the teammate/team account. Start private while confirming dataset redistribution rights. Grant the teammate maintain/write access through GitHub.
2. Put this folder's **contents at the repository root**, including `.streamlit/`, `.gitignore`, `data/` and the gzip file. Do not upload the ZIP as the application source, `.venv/`, caches, or the parent workspace.
3. Using Git from this folder (replace `YOUR_REPOSITORY_URL` with the actual repository URL):

```sh
git init -b main
git add .
git commit -m "Add portable Inventory Model Advisor"
git remote add origin YOUR_REPOSITORY_URL
git push -u origin main
```

GitHub Desktop is an equivalent option. No large-file storage or absolute local paths are required for the bundled files. Review the staged files before pushing.

## Deploy on Streamlit Community Cloud

1. Sign in at [share.streamlit.io](https://share.streamlit.io/) with the account that will maintain the app. The account owner must complete any terms/authorization prompts.
2. Give Community Cloud access to the chosen GitHub repository. Switch to the workspace matching its owner.
3. Choose **Create app → Yup, I have an app**. Select the repository, `main`, and **`app.py`** as the entrypoint.
4. In **Advanced settings**, select **Python 3.14**. This project pins dependencies tested on that version. If the platform does not offer it, test a supported version in a fresh environment before changing dependencies; do not silently use a different interpreter.
5. No secrets are needed for this bundled-data demo. Deploy and inspect the build logs.
6. Open the assigned `https://…streamlit.app` URL and verify defaults, each objective, Apply Changes, table sorting, and an earlier week's replenishment CSV. Test in a separate signed-out browser if public access is intended. Record the actual repository/app URLs in DEPLOYMENT_STATUS.md only after verification.

Official references: [deployment configuration](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [app maintenance](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app). Instructions checked November 19, 2026; platform availability can change.

## Update and maintain

Work on a branch, run the four checks, review changed results, then merge to the deployed branch. Community Cloud redeploys when that branch changes; dependency changes trigger installation. Inspect **Manage app → logs** if deployment fails; use Reboot after correcting the cause. Keep the four dependency pins and Python version synchronized. The UI uses some Streamlit CSS selectors, so visually review the dashboard after upgrades.

## Troubleshooting

| Symptom | Action |
|---|---|
| Local URL unavailable | Start Streamlit and keep its terminal open; localhost is not a public deployment. |
| Missing data / gzip read error | Restore all three files under `data/`; compare DATA_MANIFEST hashes; do not substitute an HTML download page for a CSV. |
| Missing package / unsupported widget | Use the activated Python 3.14 environment and install this requirements.txt; check `python --version` and `python -m pip check`. |
| `evaluate()` argument mismatch | Deploy app.py and engine.py from the same release; reboot the service. The versioned backend loader avoids stale imported modules and passes named options. |
| Assertions or LP failure | Check data schema, prediction coverage, nonnegative inputs, units and LP error message. Keep validation enabled; never replace failed results with example numbers. |
| Input edit does not change KPIs | Click Apply Changes. Objective changes intentionally reuse the most recently applied operating assumptions. |
| A selected week is closed to orders | Orders must arrive by September 25, 2017. The weekly view opens on the latest eligible order week for the applied lead time. Later weeks remain available for review. |
| Cloud app slow or resource-limited | Inspect logs, reduce concurrent heavy evaluations or choose suitable hosting. Results cache is bounded to 32 parameter combinations per process. |

## Handoff acceptance

The teammate should run the package locally, verify defaults, obtain repository write access from hiokeigu, and review the data/license limitations. The app is deployed; future updates to the deployed main branch propagate through Community Cloud. Repository visibility does not grant the teammate write access: add their GitHub username through Settings → Collaborators, and verify their Cloud maintenance access separately.
