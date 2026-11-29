# Simulated driver response to a lift cue: parameter research

Scope: values for a simulated FSAE driver who sees a dash "lift cue" light. The driver lifts off the throttle after a delay when the light comes ON, gets back on the throttle after a delay when it goes OFF, sometimes misses a cue entirely, and cannot make a lift shorter than some minimum. Three levels are given: good (alert, trained), typical, and tired / high workload (end of an endurance stint).

Bottom line: no published study measures exactly "foot lift from the throttle in response to a dash LED on a race car". Each number below is anchored to the closest measured setting and then adjusted. Every adjustment is labelled.
- The lift reaction and miss rate rest on direct measurements from related tasks (simple visual RT, brake-response perception time, the ISO 17488 detection response task while driving).
- The release reaction and minimum lift duration are mostly extrapolations.

---

## 1. Recommended parameters

All times are in seconds. "mean" and "sd" are **arithmetic** (not log-space) and describe **trial-to-trial** variability within one driver, not differences between drivers. To sample them, use the shifted log-normal described in section 2.

| Parameter | Good (alert, trained) | Typical | Tired / high workload | Basis (direct or extrapolated) |
|---|---|---|---|---|
| Lift reaction, mean | **0.30** | **0.45** | **0.60** | See L1–L3 |
| Lift reaction, sd | **0.06** | **0.10** | **0.18** | See L4 |
| Release reaction, mean | **0.35** | **0.50** | **0.70** | **Extrapolation**, see R1–R2 |
| Release reaction, sd | **0.08** | **0.12** | **0.22** | **Extrapolation**, see R3 |
| P(miss whole cue) | **1 %** | **3 %** | **7 %** | See M1–M3 |
| Minimum lift duration | **0.25** | **0.35** | **0.50** | **Extrapolation**, see D1–D2 |

### Justification for each number

**Lift reaction mean (light ON to throttle release begins)**
- **L1, Good = 0.30 s.** Alert young adults' simple visual RT is 231 ms raw, 213 ms after correcting for hardware delay (Woods et al. 2015, N = 1,469, finger response). Add about 0.05–0.10 s, because:
  - the response is a foot, not a finger;
  - it happens during the driving task;
  - the light is in the dash, not at fixation.

  Trained racing drivers are faster than controls on simple visual RT, by about 40 ms in Baur et al. 2006 (search snippet only; use only the relative gap). F1 starts average about 0.2 s (Formula1.com), but that is a forewarned, hand-operated launch. Treat it as a lower bound, not a target. *Partly extrapolated (foot and in-task adjustment).*
- **L2, Typical = 0.45 s.** Green's (2000) review gives 0.70–0.75 s for fully anticipated brake responses (Markkula et al. 2016, citing Green). Marc Green's own summary splits the expected case into about **0.5 s perception plus 0.2 s movement**. A throttle lift has essentially no transfer movement, so it corresponds to the perception part, at most about 0.5 s. A cue at the same track location every lap is partly anticipated, so typical is set slightly below 0.5 s. *Direct anchor, minus the movement component.*
- **L3, Tired = 0.60 s.** This is anchored at the upper end of in-drive measurements: head-mounted DRT RT while driving in a simulator was 0.569 s on straights and 0.600 s on curves (Merat et al. 2015; manual response, pooled over baseline and secondary-task conditions). For scale, Basner & Dinges 2011 found this effect of sleep loss after one night of total sleep deprivation:
  - median RT rose by +67 ms;
  - mean RT rose by +264 ms (the mean includes lapses).

  An FSAE endurance stint (roughly 11 km, about 12–15 min; not verified here) is far milder than sleep deprivation. So +0.15 s over typical is a deliberately conservative high-workload value, not a measured stint effect. *Extrapolation of the size of the fatigue shift.*
- **L4, sd.** Woods 2015 trial-to-trial SD is 40.0 ms, a CV of 17.1 %. The replication sample had 52.7 ms (CV 21.9 %).
  - Good uses a CV of about 20 %.
  - Typical uses about 22 %.
  - Tired uses about 30 %. Fatigue mainly stretches the right tail: Lim & Dinges 2008 report increased skew and a second "lapse" mode. *Good and typical are direct; tired is extrapolated.*

**Release reaction mean (light OFF to throttle re-applied)**
- **R1.** No study was found that measures the reaction to a light going **off**, or the time to re-press the same pedal. Our estimate is the lift reaction plus about 0.05–0.10 s. The reasons:
  - a light turning off is a weaker cue than a light turning on (assumption, not sourced);
  - the foot has to travel back and re-press the pedal. The only foot movement figure found is about 0.2 s for accelerator-to-brake transfer (Green, via visualexpert.com). Re-pressing the pedal the foot is hovering over should take less than that, so 0.2 s is an upper bound on the added movement.

  *Extrapolation.*
- **R2.** A real driver often re-applies throttle at corner exit based on their own judgement rather than the light. If the model ties re-application to the light, these values are reasonable. If not, release may be dominated by vehicle and track state.
- **R3, sd.** Same CV logic as L4, made slightly wider because two components (detection and movement) each add variability. *Extrapolation.*

**Probability of missing a whole cue.** Define a miss operationally as **no lift starting before the cue turns off** (or within 2.5 s, matching the ISO 17488 DRT response window of 100–2500 ms; Stojmenova & Sodnik 2018). Slow responses, such as PVT lapses over 500 ms, belong in the RT tail. Do **not** count them as misses too, or they are counted twice.
- **M1, Good = 1 %.** In the DRT, detection accuracy for a brief, randomly timed LED was about 97 % in a non-driving venue (3 % misses; NHTSA DOT HS 812 800, Ranney et al. 2019). A cue that repeats at the same place every lap and stays on for seconds is easier to catch than that, so we use a third of the measured miss rate. *Extrapolation downward from a direct measurement.*
- **M2, Typical = 3 %.** Set equal to the non-driving DRT miss rate (3 %), below the 7 % in-simulator figure in M3. The assumption is that anticipating a cue that repeats every lap offsets the extra workload of real driving. *Direct anchor plus that assumption.*
- **M3, Tired = 7 %.** Remote (visual) DRT accuracy in the driving simulator was **93 %** (7 % misses), pooled over in-vehicle tasks that included a deliberately overloading 2-back task. The tactile DRT was 86 %. Treat 7 % as an **upper bound** for a sustained, anticipated cue under real workload. Fatigue-only comparison, derived from Basner & Dinges 2011 Table 4:
  - 1–5 nights of 4 h sleep added +1.2 to +7.8 lapses per 10-min PVT, out of about 94 stimuli (stimulus count from Basner et al. 2011 PVT-B, 93.6). That is roughly +1 % to +8 % slow responses.
  - Those are slow responses, not omissions. So they support a tired miss rate of "several percent" only loosely.

  *Direct anchor, used as an upper bound.*

**Minimum lift duration (shortest lift the driver will reliably perform)**
- **D1, floor about 0.2 s.** Maximal-rate foot tapping by healthy young adults is about 50–55 taps in 10 s (Pribble et al. 2021 group; search snippet only), so about 0.18–0.2 s per full down-up cycle. This is a maximal, practised, repetitive movement, not a reliable deliberate on-off action on a sprung pedal while driving. It is a hard floor. *Snippet-level evidence.*
- **D2, chosen values 0.25 / 0.35 / 0.50 s.** Two things push the practical minimum above the floor.
  - The return to throttle is a second response to a second stimulus (the light going off). The psychological refractory period literature shows that a second response is delayed when its stimulus closely follows the first (Pashler 1994). No numeric value was verified in this research.
  - A driver is unlikely to execute a lift that pays off only a fraction of a second of coasting.

  The chosen values are therefore engineering judgement scaled with level. A cue shorter than the minimum should either be skipped (counted as a miss) or stretched to the minimum, whichever the simulator's design prefers. *Extrapolation; no direct measurement found.*

---

## 2. Distribution shape (recommended implementation)

- RT distributions are **positively skewed**. The standard model families are ex-Gaussian and shifted log-normal.
  - Basner et al. 2011 (PVT-B) analysed RTs after log-transforming RT minus 99 ms, which is a shifted log-normal with a floor near 0.1 s.
  - ISO 17488 (as described by Stojmenova & Sodnik 2018) treats responses under 100 ms as anticipations, not valid reactions.
  - Lim & Dinges 2008: with sleep loss the right tail grows and the distribution becomes bimodal (normal responses plus lapses).
- **Recommendation:** sample `RT = 0.10 + X`, where `X ~ LogNormal` is fitted so that `E[RT]` equals the table mean and `SD[RT]` equals the table sd. In log space, with m = mean − 0.10 and s = sd:
  - σ² = ln(1 + s²/m²)
  - μ = ln(m) − σ²/2
- **Optional for "tired":** use a two-component mixture to reproduce the lapse mode, for example 92 % from the main log-normal and 8 % from a slow component with mean about 1.0 s. This mixture is extrapolated from the PVT shape, not fitted to driving data.
- Markkula et al. 2016 also found log-normal distributions fit brake-onset timing in naturalistic near-crashes. This is supporting evidence for the shape family, not for these exact values.

---

## 3. Caveats

- **Lab versus track.** Most anchors come from:
  - laboratory simple-RT tasks with a finger response;
  - simulator DRT studies, where the stimulus is a random-time LED and the response is a finger button;
  - road-traffic braking studies.

  None uses a race car, a foot lift, or a dash cue.
- **Expected versus unexpected.** Expectancy is the largest single factor in driver RT: Green's review gives 0.70–0.75 s anticipated versus 1.25 s unexpected versus 1.5 s surprise (via Markkula et al. 2016). A lift cue that appears at the same track position every lap is highly anticipated, so trained drivers may begin lifting before the light, using track landmarks. Our model has no anticipatory or negative-delay lifts. That makes the "good" level conservative, and real drivers may beat it.
- **Urgency.** Summala (2000, via Markkula et al. 2016) showed that urgency also shortens RT. A lift cue carries low urgency (missing it costs energy, not safety), which argues for slower and more often missed responses than in braking studies.
- **Fatigue may be small over a single stint.** In a simulated 120-min race at about 40 °C, eight trained racing drivers' cognitive response times got *faster* over time (Bird et al. 2025). Woods 2015 found only +9 ms slowing across a 120-trial session. Large fatigue effects in the literature come from sleep deprivation, not 15–30 min of high-engagement driving. The "tired" column is therefore a stress-test setting, not a measured end-of-stint value. The FSAE endurance format (about 22 km, one driver change) is from general knowledge and was not verified here.
- **DRT miss rates are for a random-time, brief, unexpected stimulus with a manual response.** They overstate misses for a predictable cue but may understate misses when the cue appears exactly during peak visual demand, such as corner entry with eyes far ahead. A peripheral dash LED can be missed during high visual load (Stojmenova & Sodnik 2018).
- **Individual differences.** Between-subject SD of simple RT (26.8 ms in Woods 2015) is comparable to within-subject SD. A population of simulated drivers could draw a per-driver mean offset as well as per-trial noise.

---

## 4. References

Status key: **[opened]** means full text or the relevant page was read. **[secondary]** means the content is known only through another source we opened. **[snippet]** means it was seen only in search-result summaries and not verified.

1. Woods, D. L., Wyma, J. M., Yund, E. W., Herron, T. J., & Reed, B. (2015). Factors influencing the latency of simple reaction time. *Frontiers in Human Neuroscience*, 9, 131. https://pmc.ncbi.nlm.nih.gov/articles/PMC4374455 **[opened]** Used: mean SRT 230.8 ms raw / 213 ms corrected; trial SD 40.0 ms, CV 17.1 % (Exp. 1, N = 1,469); 237.8 ms, trial SD 52.7 ms, CV 21.9 % (Exp. 2); 228.1 to 237.2 ms across the session. Co-authors beyond Woods are from memory and were not checked on the page.
2. Markkula, G., Engström, J., Lodin, J., Bärgman, J., & Victor, T. (2016). A farewell to brake reaction times? Kinematics-dependent brake response in naturalistic rear-end emergencies. *Accident Analysis & Prevention*. https://eprints.whiterose.ac.uk/102162/ **[opened]** Used: summary of Green (2000): 0.70–0.75 s anticipated, 1.25 s unexpected, 1.5 s surprise; Summala (2000) urgency critique; log-normal fits.
3. Green, M. (2000). "How long does it take to stop?" Methodological analysis of driver perception-brake times. *Transportation Human Factors*, 2(3), 195–216. **[secondary]** Values are taken via ref. 2 and ref. 4. The journal page could not be opened (403), and the search results gave conflicting DOIs, so none is given here.
4. Green, M. Driver reaction time (web resource, Visual Expert). https://www.visualexpert.com/Resources/reactiontime.html **[opened]** Used: expected about 0.7 s = 0.5 s perception + 0.2 s movement; unexpected about 1.25 s; surprise 1.5 s = 1.2 s + 0.3 s.
5. Green, M. Let's get real about perception-response time (web resource, Visual Expert). https://visualexpert.com/Resources/realprt.html **[opened]** Used only for context on Olson & Sivak (1986): median about 1.1 s, 5th percentile 0.8 s. Olson & Sivak itself is **[secondary]**.
6. Summala, H. (2000). Brake reaction times and driver behavior analysis. *Transportation Human Factors*, 2(3). **[secondary]** Known only via ref. 2.
7. Merat, N., Kountouriotis, G., Tomlinson, A., Carsten, O., & Engström, J. (2015). Performance on the Detection Response Task during driving: separating the manual and cognitive element of the secondary task. 4th International Driver Distraction and Inattention Conference, Sydney. https://eprints.whiterose.ac.uk/93191/ **[opened]** Used: head-mounted DRT RT 0.569 s (straight) and 0.600 s (curve); stimuli every 3–5 s; N = 17.
8. Ranney, T. A., Baldwin, G. H. S., Skuce, I. A., Smith, L. A., & Mazzae, E. N. (2019). *Detection response task evaluation for driver distraction measurement for auditory-vocal tasks: Experiment 2* (DOT HS 812 800). NHTSA. https://rosap.ntl.bts.gov/view/dot/43664/dot_43664_DS1.pdf **[opened]** Used: DRT accuracy about 97 % non-driving; 93 % remote (visual) DRT and 86 % tactile DRT in the simulator; N = 192; hits are responses from 100 ms to 2.5 s; simulator brake RT 1.29 s expected vs 1.93 s unexpected.
9. Stojmenova, K., & Sodnik, J. (2018). Detection-Response Task—uses and limitations. *Sensors*, 18(2), 594. https://pmc.ncbi.nlm.nih.gov/articles/PMC5855461 **[opened]** Used: ISO 17488 DRT protocol (stimulus every 3–5 s, hit window 100–2500 ms); visual DRT stimuli can be missed during head and eye movements.
10. ISO 17488:2016. Road vehicles — Transport information and control systems — Detection-response task (DRT) for assessing attentional effects of cognitive load in driving. https://www.iso.org/standard/59887.html **[snippet]** Scope page only; the standard itself was not read.
11. Basner, M., & Dinges, D. F. (2011). Maximizing sensitivity of the Psychomotor Vigilance Test (PVT) to sleep loss. *SLEEP*, 34(5), 581–591. https://pmc.ncbi.nlm.nih.gov/articles/PMC3079937 **[opened]** Used: under total sleep deprivation, mean RT +264 ms and median RT +67 ms; extra lapses of 10.73 (23 h), 11.07 (33 h), and 1.21–7.82 (1–5 nights of 4 h sleep); lapse = RT ≥ 500 ms.
12. Basner, M., Mollicone, D., & Dinges, D. F. (2011). Validity and sensitivity of a brief psychomotor vigilance test (PVT-B) to total and partial sleep deprivation. *Acta Astronautica*, 69, 949–959. https://www.med.upenn.edu/uep/assets/user-content/documents/Basner2011-ValidityandsensitivityofabriefPVT.pdf **[opened]** Used: 93.6 stimuli per 10-min PVT; RTs log-transformed after subtracting 99 ms; lapse frequency 9.6 % pooled over alert and sleep-deprived bouts (not a baseline).
13. Lim, J., & Dinges, D. F. (2008). Sleep deprivation and vigilant attention. *Annals of the New York Academy of Sciences*, 1129, 305–322. https://www.med.upenn.edu/uep/assets/user-content/documents/LimDinges2008VigilantAttention.pdf **[opened]** Used: sleep deprivation slows responses, increases lapses and increases right skew, producing a bimodal RT distribution; enhanced time-on-task effect; a 500 ms threshold separates baseline from 88 h of sleep deprivation by 19.2 %. Volume and pages are from memory, not verified.
14. Bird, S. R., Troynikov, O., Watson, C., Cohen, M., & Sostaric, S. (2025). Cold water ingestion ameliorates increase in core temperature and discomfort during simulated motor racing in a hot environment: a randomized trial. *Frontiers in Sports and Active Living*, 7. https://www.frontiersin.org/articles/10.3389/fspor.2025.1514963/full **[opened]** Used: response times got faster across a 120-min simulated race at about 40 °C (N = 8 trained drivers).
15. Formula 1 (n.d.). Rapid decisions, driver skills and intricate procedures – why race starts are... https://www.formula1.com/en/latest/article/rapid-decisions-driver-skills-and-intricate-procedures-why-race-starts-are.3uziERC5iPE5EYOPRmerXU **[opened]** Used: drivers launch about 0.2 s after lights out, on average.
16. McLaren Racing. Carlos Sainz / Lando Norris reaction time. https://www.mclaren.com/racing/team/carlos-sainz-lando-norris-reaction-time/ **[snippet]** Claims start reactions of 0.2–0.3 s. Not verified.
17. Baur, H., Müller, S., Hirschmüller, A., Huber, G., & Mayer, F. (2006). Reactivity, stability, and strength performance capacity in motor sports. *British Journal of Sports Medicine*, 40(11), 906–911. https://pmc.ncbi.nlm.nih.gov/articles/PMC2465029 **[snippet]** Pages returned a CAPTCHA or 403 and were not opened. The snippet reports simple RT of 330.8 ± 20.3 ms for drivers vs 370.4 ± 28.9 ms for controls (8 drivers vs 10 controls). Title and authors are from memory and the snippet; use only the relative gap.
18. Pribble, B. et al. (2021). An evaluation of the reliability of the foot-tapping test in a healthy sample. https://www.pubmed.gov/34385026/ and the related conference abstract https://digitalcommons.wku.edu/ijesab/vol11/iss5/40 **[snippet]** About 51–54 taps in 10 s for healthy adults aged 18–31.
19. Pashler, H. (1994). Dual-task interference in simple tasks: data and theory. *Psychological Bulletin*, 116(2), 220–244. **[snippet]** Used qualitatively only, for the psychological refractory period. No numeric value was taken.
20. Van Dongen, H. P. A., Maislin, G., Mullington, J. M., & Dinges, D. F. (2003). The cumulative cost of additional wakefulness. *SLEEP*, 26(2), 117–126. https://www.med.upenn.edu/uep/assets/user-content/documents/Van_Dongen_Dinges_Sleep_26_3_2003.pdf **[snippet]** Background only: lapses grow roughly linearly with cumulative wakefulness beyond 15.84 h a day. Not used for any number.

Sources looked for but not obtained (no numbers taken): Olson & Sivak 1986 (primary text); Davies & Watts 1969/1970 on accelerator-to-brake movement time (SWOV abstracts only); the 1991 *Ergonomics* paper "Accelerator-to-brake movement times" (403); NHTSA DOT HS 812 389 on older drivers' foot movements (403); Rundus, McGehee & Schwarz 2022, a regenerative-braking foot behaviour study (opened, but it gives no absolute times); Olsson & Burns PDT miss rates (403).
