# AI finance team for Microsoft Copilot

One CFO agent. Eight skill packs. 65 finance specialists. Microsoft limits an agent to 8 skills, so the specialists are grouped inside them.

Checked against Microsoft's documentation on 26 December 2026. Menus may move.

## What you need
- A **work or school Microsoft 365 account** with Copilot Chat. The free personal Copilot is not covered by these steps.
- A computer with a web browser. Setup is easier there than on a phone.
- Agents switched on by your administrator. Microsoft's pages differ on whether you also need a paid Copilot licence. If you see **New agent**, try it. If not, ask your administrator.

## Part A: Build it once (about 30 minutes)
1. Unzip this kit. Do **not** unzip the 8 files inside `skills`.
2. Open https://m365.cloud.microsoft and sign in.
3. Select **Agents & Skills**, then **New agent**, then **Skip to configure**.
4. **Name:** `CFO Finance Team`
5. **Description:** `Answers finance questions for a business owner: cash, profit, budget, tax, audit, risk and controls. Uses the finance workbook the user attaches.`
6. **Instructions:** open `AGENT-INSTRUCTIONS.txt`, copy everything, paste it.
7. **Model:** choose **Think deeper**.
8. **Capabilities:** switch on **Create documents, charts, and code**.
9. **Skills:** expand it, select **Add**, and upload one zip from the `skills` folder. Repeat until all 8 are there.
10. **Knowledge:** leave empty. Do not put your workbook here, because people you share the agent with might see it.
11. **Starter prompts:** add the five from Part B.
12. Go to **Try it**. Do the test below. Then select **Create**.

### Test before you trust it
Type: `Use the sample company. How much cash do we have, and what is the lowest point in the next 13 weeks?`

The answer must say **SAMPLE DATA** and show these figures:

| Figure | Correct value |
|---|---|
| Cash today | 54,548 |
| Lowest cash | -91,855, in the week starting 26 January 2027 |

If the figures differ or it says CALCULATOR NOT AVAILABLE, do not use it for real numbers yet.

## Part B: Use it
1. Fill in `finance-workbook-blank.xlsx`. Start with the 8 blue tabs. Save it with a new name.
2. Open the agent and start a **new chat**.
3. Attach your workbook with the **+** button.
4. Ask one question:
   - `Cash is tight. What do we do?`
   - `How did last month go?`
   - `Why is our profit falling?`
   - `Can we afford two new people?`
   - `Are we ready for the external auditor?`
5. Check the first line. It should name your workbook and must not say SAMPLE DATA.
6. Check the figures that matter against your bank or accounts. Then do the first action.
7. For a big decision, open another new chat, attach the workbook, paste the answer and ask: `Act as the independent checker. What is wrong or missing?`

### Routine
| When | Update | Ask |
|---|---|---|
| Monday | cash-position, receivables, payables | Is our cash safe? |
| Monthly | monthly-pnl, debt, tax-calendar | How did last month go? |
| Quarterly | risks, controls, audit-requests | Do a full risk review |

## Part C: Share it
- **Same organisation:** open the agent, select **Share**, add people, choose **Can chat**.
- **Friends outside your organisation:** agent sharing works only inside one organisation. Send them this kit. They follow Part A in their own account.

## If something goes wrong
| Problem | Try |
|---|---|
| No **New agent** | Use your work account, or ask your administrator about agent access |
| No **Skills** section | Ask your administrator. As a fallback, upload `SKILL.md` from the packs as knowledge files. The calculator will not work that way |
| It says SAMPLE DATA but you attached a file | Type: `Use the workbook I attached` |
| CANNOT CALCULATE | It names the tab and cell. Fix it, save, attach again |

## Different from the Claude version
- In Claude, specialists run as separate agents, and the checker works separately from the team. In Copilot, one agent plays all the roles, so it checks its own work. That is weaker. Use step 7 for big decisions.
- Copilot does not save reports in a folder. Ask for a Word file.

AI makes mistakes. Tax, audit and legal work needs a qualified professional. This is an independent project, not made or endorsed by Microsoft or Anthropic.
