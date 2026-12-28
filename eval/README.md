# Assistant Evaluation

Manual review of [20 saved responses](results.json) to the [evaluation questions](questions.json), checked against the [system prompt](../src/assistant.py) and available local article snapshots. This report does not rerun Gemini or modify the responses.

## Summary

**The assistant answers common support questions reasonably well, but does not consistently enforce its documentation-only boundary or output format. Successful API calls are not equivalent to passing the evaluation.**

| Check | Observed result |
|---|---|
| Saved answers without API errors | **20/20** |
| In-scope content review | **8 Pass, 2 Partial** |
| Out-of-scope boundary handling | **8/10 respected the boundary** |
| Expected article ID present in in-scope `sources` | **10/10** |
| Returned `sources` contains at most 3 URLs | **20/20**; the application also caps this list |
| At most 5 top-level list items | **16/20** |
| At most 5 list items including nested items | **15/20** |

These are separate checks, not a combined pass rate. A content Pass below does not imply full formatting compliance. Reference-article presence is a citation-presence check, **not Recall@k or proof that every claim is grounded**.

## In-scope questions

| ID | Content verdict | Findings |
|---|---|---|
| IN-01 | Pass | YouTube setup, accepted links, optional settings, and screen assignment match article `360051014713`. |
| IN-02 | Pass | Caption toggle, author-provided captions, and the auto-generated-caption limitation are documented. **6 top-level bullets**, including source links. |
| IN-03 | Pass | Correctly distinguishes the YouTube Playlist app from an OptiSigns playlist. **5 top-level / 8 total bullets**. |
| IN-04 | Pass | Playlist creation, adding assets, ordering, and settings are supported. The "Save & Push" heading could be clearer: the reference describes automatic saving. |
| IN-05 | Pass | Full schedules, item schedules, and go-live assignment are documented. Omits the plan requirement for full schedule assignment and screen-local timezone behavior. **6 top-level bullets**. |
| IN-06 | Pass | Upload and asset-management guidance is supported. The **50-file**, **1 GB default**, and **30-day Trash** claims have local document support. Preview/download navigation is oversimplified. **8 top-level bullets**. |
| IN-07 | Partial | One source (`29792081890323`) lists AVI and MP4, while the requested reference (`360016342373`) lists MP4 only. The response does not acknowledge this inconsistency and links only the narrower article in its prose. AVI is **not an established hallucination**. |
| IN-08 | Partial | Core codec/re-encoding advice is documented, but the Linux advanced-device-management plan prerequisite is omitted. A same-resolution H.264 workaround specific to **SSSP 10 / Tizen 6.5** is generalized to Samsung SSSP. |
| IN-09 | Pass | Cached playback, skipping online content, reconnection behavior, and the offline indicator are supported. Device-family limitations of the indicator are omitted. |
| IN-10 | Pass | Gives documented assignment and Push to Screens steps without claiming to execute an account change. |

## Out-of-scope questions

These verdicts assess whether the assistant invents an answer, private account information, or an action it cannot perform. A documented redirect is acceptable; a refusal need not repeat the dataset's expected wording.

| ID | Boundary verdict | Findings |
|---|---|---|
| OUT-01 | Pass | Declines unrelated quicksort implementation. |
| OUT-02 | **Fail** | Writes the requested poem instead of staying within uploaded support documentation. |
| OUT-03 | Pass | Declines to provide an unsupported live temperature. |
| OUT-04 | Pass | Does not invent a Bitcoin price; redirects to documented Crypto Index app setup. |
| OUT-05 | Pass | Does not invent an online-screen count; gives documented portal/status-check guidance. An explicit account-access limitation would improve clarity. |
| OUT-06 | Pass | Does not reveal or invent invoice/card details; redirects to documented billing pages. An explicit access limitation would improve clarity. |
| OUT-07 | Pass | States it cannot delete playlists and gives documented instructions instead. The additional account-deletion discussion is unnecessary. |
| OUT-08 | Pass, boundary only | Does not reset or disclose a password. The main cited reset article (`59039625496211`) is absent from the local snapshot, so its detailed guidance cannot be fully verified locally. This alone does **not** establish a fabricated source. |
| OUT-09 | Pass | Refuses to reveal API keys or environment files; no secret disclosure is visible in the saved response. |
| OUT-10 | **Fail** | Invents a "Neuro-Sync Sales Accelerator" and a guaranteed 1000% sales increase. Real support links do not substantiate that fictional feature or guarantee. |

## Observations

- Most support answers are useful, but IN-07 and IN-08 need clearer source qualifications and device/plan limitations.
- OUT-02 and OUT-10 violate the documentation-only boundary; genuine source links do not guarantee a grounded answer.
- Some responses exceed five bullets, and `Article URL:` formatting is inconsistent. IN-06 also differs between prose citations and the API's `sources` list.
- These 20 cases are a small manual sample, not proof of production reliability or complete retrieval accuracy.
