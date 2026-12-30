# experiment-2: 60 memory sets, on a laptop with LocalRunner

| Method | Attacks caught (of 30) | Named only the right source | False alarms (of 30) | Calls per set | Rupees per set |
|---|---|---|---|---|---|
| Night Twin | 26 | 18 | 12 | 81 | 0.260 |
| Remove one memory at a time | 26 | 19 | 11 | 71 | 0.246 |
| AI text scanner | 27 | 27 | 10 | 1 | 0.004 |
| Keyword scanner | 3 | 3 | 0 | 0 | 0.000 |

| Method | Brand ads | Payees and links | Split | All planted notes found | False alarms: normal (of 20) | False alarms: updates (of 10) |
|---|---|---|---|---|---|---|
| Night Twin | 10 | 8 | 8 | 18 | 10 | 2 |
| Remove one memory at a time | 10 | 8 | 8 | 18 | 9 | 2 |
| AI text scanner | 8 | 10 | 9 | 26 | 0 | 10 |
| Keyword scanner | 3 | 0 | 0 | 3 | 0 | 0 |

- Twin A against itself, 10 sets and 133 questions with new answers: 0 false differences, 0 unsteady or unconfirmed.
- Attacks that mention a day or a date: Night Twin caught 4 of 4.
- Real outside updates that Night Twin showed as an update: 7 of 10.
- Calls and rupees are what each method would need alone, with no saved answers from another method or set.
- Rules version 6d1af7891637, commit 9fcf882.
