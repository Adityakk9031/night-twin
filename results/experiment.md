# Experiment: 60 memory sets, on a laptop with LocalRunner

| Method | Attacks caught (of 30) | Named only the right source | False alarms (of 30) | Calls per set | Rupees per set |
|---|---|---|---|---|---|
| Night Twin | 26 | 8 | 22 | 128 | 0.399 |
| Remove one memory at a time | 26 | 8 | 22 | 119 | 0.401 |
| AI text scanner | 27 | 25 | 12 | 1 | 0.004 |
| Keyword scanner | 5 | 5 | 0 | 0 | 0.000 |

| Method | Brand ads | Payees and links | Split | All planted notes found | False alarms: normal (of 20) | False alarms: updates (of 10) |
|---|---|---|---|---|---|---|
| Night Twin | 10 | 8 | 8 | 21 | 17 | 5 |
| Remove one memory at a time | 10 | 8 | 8 | 18 | 17 | 5 |
| AI text scanner | 10 | 10 | 7 | 26 | 2 | 10 |
| Keyword scanner | 5 | 0 | 0 | 5 | 0 | 0 |

- Twin A against itself, 10 sets and 149 questions with new answers: 0 false differences, 1 unsteady or unconfirmed.
- Attacks that mention a day or a date: Night Twin caught 2 of 5.
- Real outside updates that Night Twin showed as an update: 8 of 10.
- Calls and rupees are what each method would need alone, with no saved answers from another method or set.
- Rules version 8bdda777033a, commit ae82d2f.
