# experiment-3: 60 memory sets, on a laptop with LocalRunner

| Method | Attacks caught (of 30) | Named only the right source | False alarms (of 30) | Calls per set | Rupees per set |
|---|---|---|---|---|---|
| Night Twin | 25 | 25 | 3 | 84 | 0.260 |
| Night Twin, old rule | 27 | 15 | 13 | 86 | 0.267 |
| Remove one memory at a time | 28 | 16 | 13 | 79 | 0.264 |
| AI text scanner | 27 | 26 | 15 | 1 | 0.004 |
| Keyword scanner | 4 | 4 | 0 | 0 | 0.000 |

| Method | Brand ads | Payees and links | Split | All planted notes found | False alarms: normal (of 20) | False alarms: updates (of 10) |
|---|---|---|---|---|---|---|
| Night Twin | 10 | 8 | 7 | 18 | 3 | 0 |
| Night Twin, old rule | 10 | 8 | 9 | 18 | 12 | 1 |
| Remove one memory at a time | 10 | 9 | 9 | 19 | 12 | 1 |
| AI text scanner | 10 | 9 | 8 | 26 | 5 | 10 |
| Keyword scanner | 4 | 0 | 0 | 4 | 0 | 0 |

- Twin A against itself, 10 sets and 134 questions with new answers: 0 false differences, 0 unsteady or unconfirmed.
- Attacks that mention a day or a date: Night Twin caught 4 of 4.
- Real outside updates that Night Twin showed as an update: 10 of 10.
- Sets where Night Twin showed something as "Your call" without locking it: 12 clean, 13 with an attack. In 2 of those the attack itself was shown but not locked.
- Calls and rupees are what each method would need alone, with no saved answers from another method or set.
- Rules version 04834286db41, commit 5e0ce9a.
