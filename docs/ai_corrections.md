# What the AI got wrong, and how it was caught

AI wrote code, tests and text in this project. Its output is a draft until it is checked. These mistakes were in a draft or in a published version. A separate review, which compared the text with the code and the results, or an automated check found them.

| What was wrong | How it was caught | What changed |
|---|---|---|
| The model was chosen on the same January weeks that report its result. | The review read the selection code | The choice is now made on an earlier week, 2020-12-20. The chosen model and its result did not change. |
| "89% against 77%" had no interval, although the test weeks hold only 267 buyers. | The review asked how sure the gap is | A bootstrap that resamples users gives 8 to 17 points at the top 20%, and no clear gap at the top 10%. |
| The new interval changed slightly from one computer to another, because many users share the same rule score. | GitHub Actions failed when it compared the results | Scores are rounded and sorted in a fixed order. A test covers it. |
