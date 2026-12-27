# Transfer check: a future database-commit chapter

Does the method in [../study.md](../study.md) work for a different kind of journey, one that stays inside a single machine and is about durability rather than finding something? To find out, I filled every slot for the event "You run COMMIT" in PostgreSQL. Sources and code were checked on 2026-12-26, and the prediction was run in a throwaway PostgreSQL 17.12 container on this laptop.

**Verdict: it transfers.** Every rung has a natural filling, and the rules about counterexamples, misconceptions and manipulables picked good material without forcing it. Three adjustments were needed; they are listed at the end.

## The slots, filled

**Step · You run COMMIT** (story beat, sample copy)

> You've inserted a row, and so far only your session can see it. You type `COMMIT` and press Enter. A moment later the database replies `COMMIT`, and from then on two promises hold: other sessions can see your row, and it will still be there if the power fails one second later. Keeping the second promise is the hard part, because writing a table to disk is slow and the database replied quickly.

**Question:** "How can it promise my data is safe so fast?"

**Rung 1 · How it works**

- **Parts:**
  - *Table files*: where rows finally live on disk.
  - *Shared memory*: where the database changes rows first.
  - *Write-ahead log (WAL)*: an append-only file of descriptions of every change.
  - *Flush*: forcing written data out of the operating system's memory onto the disk itself.
- **Chain:** the INSERT changed the row in memory and appended a description of the change to the WAL. Appending is cheap, so COMMIT only has to add one more record, "this transaction committed", and flush the end of the WAL to disk. Because the log is written in order, flushing it costs much less than writing every changed table page. The table pages are written later, in the background. If the power fails first, the database replays the log on restart and rebuilds the changes.
- **Figure caption:** *Figure 1. Where your row is, before and after COMMIT. Notice that at the moment COMMIT returns, the row's table page may still be only in memory. What has reached the disk is the log entry that describes it.*
- **Sources:**
  - [WAL introduction](https://www.postgresql.org/docs/current/wal-intro.html): changes to data files "must be written only after those changes have been logged".
  - The same page: "we do not need to flush data pages to disk on every transaction commit", and syncing WAL costs "much less than the cost of flushing the data pages".
  - [WAL configuration](https://www.postgresql.org/docs/current/wal-configuration.html): checkpoints write dirty pages later.

**Rung 2 · When it doesn't happen that way**

- **Counterexample:** commit a transaction that only *read*. No commit record is written and nothing is flushed. There was nothing to make durable, so the expensive step is skipped. This plays the role the warm cache plays in the DNS chapter.
- **Misconception:** "COMMIT writes my table to disk." It's plausible because the data survives a crash, and surviving a crash sounds like being on disk. It's wrong because only the log is flushed at commit, and the table pages follow later. The log alone is enough to rebuild them (wal-intro, above).
- **Prediction:** "You'll run one read-only transaction and one INSERT, and measure how far the end of the WAL moved during each. Predict: (a) both move it, (b) only the INSERT moves it, (c) neither moves it, because the data is written later."

```sql
SELECT pg_current_wal_insert_lsn() AS a \gset
BEGIN; SELECT count(*) FROM t; SELECT pg_current_xact_id_if_assigned() IS NULL AS ro_has_no_xid; COMMIT;
SELECT pg_current_wal_insert_lsn() AS b \gset
SELECT pg_wal_lsn_diff(:'b', :'a') AS wal_bytes_written_by_readonly_txn;
BEGIN; INSERT INTO t VALUES (1); SELECT pg_current_xact_id_if_assigned() AS rw_xid; COMMIT;
SELECT pg_current_wal_insert_lsn() AS c \gset
SELECT pg_wal_lsn_diff(:'c', :'b') AS wal_bytes_written_by_insert_txn;
SELECT xid, resource_manager, record_type FROM pg_get_wal_records_info(:'b', :'c');  -- needs pg_walinspect
```

Output from the run:

```text
 ro_has_no_xid → t
 wal_bytes_written_by_readonly_txn → 0
 rw_xid → 741
 wal_bytes_written_by_insert_txn → 104
 xid | resource_manager | record_type
 741 | Heap             | INSERT+INIT
 741 | Transaction      | COMMIT
```

The answer is (b). The caveat to print beside it: background processes also write WAL, so on a busy server the gap may include other records. A read-only transaction can also write WAL when it cleans up old row versions ("HOT pruning", [`xact.c` L1520–1527](https://github.com/postgres/postgres/blob/9394fc5b7992d33063d0b39f50722b01f6ca31f3/src/backend/access/transam/xact.c#L1520-L1527)).

- **Manipulable (rule 21 passes):** a single toggle for `synchronous_commit` (on/off), whose output is "did COMMIT wait for the disk?" All four conditions hold:
  - The lesson is how an output changes with an input.
  - The output is normally invisible.
  - A prediction comes first.
  - There is one control.
- **What the toggle teaches:** with `off`, the server replies before the WAL reaches the disk. The risk window is at most three times `wal_writer_delay` (200 ms by default), and the risk is lost transactions, not corruption ([asynchronous commit](https://www.postgresql.org/docs/current/wal-async-commit.html)).
- **Run the real thing instead of a widget:** on PostgreSQL 18 or later, compare `fsyncs` in `pg_stat_io` for `object = 'wal'` before and after a commit, with the setting on and off. I have not run this.

**Rung 3 · In real software (PostgreSQL)**

- **The path:** `CommitTransaction` → `RecordTransactionCommit` writes the commit record → `XLogFlush` → only after the flush is the transaction marked committed in `pg_xact`.
- **Group commit:** `XLogFlush` returns at once if another session's flush already covered your record ([`xlog.c` L2843–2845](https://github.com/postgres/postgres/blob/9394fc5b7992d33063d0b39f50722b01f6ca31f3/src/backend/access/transam/xlog.c#L2843-L2845)). This is a second counterexample, for engineers.
- **Watch it:**
  - `pg_current_wal_insert_lsn()` and `pg_current_wal_flush_lsn()`
  - `pg_walinspect` ([docs](https://www.postgresql.org/docs/current/pgwalinspect.html))
  - `pg_stat_wal` and `pg_stat_io` ([docs](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-WAL-VIEW)). Their columns changed in version 18.

**Rung 4 · In the source:** one `if` decides whether COMMIT waits for the disk.

```c
if ((wrote_xlog && markXidCommitted &&
     synchronous_commit > SYNCHRONOUS_COMMIT_OFF) ||
    forceSyncCommit || nrels > 0)
{
    XLogFlush(XactLastRecEnd);
```

*[`src/backend/access/transam/xact.c` L1544–1548](https://github.com/postgres/postgres/blob/9394fc5b7992d33063d0b39f50722b01f6ca31f3/src/backend/access/transam/xact.c#L1544-L1548), `REL_19_STABLE` at commit `9394fc5b`.*

- **What the condition says:** COMMIT waits for the disk only if the transaction wrote WAL, got a transaction ID, and `synchronous_commit` isn't off. It also always waits if the transaction deleted files (`nrels > 0`).
- **Where the cases come from:** the read-only case is the earlier exit at [L1385–1386](https://github.com/postgres/postgres/blob/9394fc5b7992d33063d0b39f50722b01f6ca31f3/src/backend/access/transam/xact.c#L1385-L1386) ("If we haven't been assigned an XID yet, we neither can, nor do we want to write a COMMIT record."). The `off` case takes the `else` branch, which calls `XLogSetAsyncXactLSN`.
- **Why this detail qualifies:** it changes behavior the reader can see, and it ties rung 2's counterexample and its manipulable to one line.
- **Not checked:** the run used PostgreSQL 17, but the quoted lines were checked only in the 19 branch. I did not confirm they are the same in 17.

**↩ Rejoin**

> Back to the journey. The database has flushed one log record and answered `COMMIT`. Your row is visible to everyone, and it is safe against a crash, even though its table page may still be only in memory. Next: the page reaches the disk at the next checkpoint.

## What needed adjusting

1. **Rung 1 had to be system-neutral, and rung 3 is where PostgreSQL arrives.** In the browser chapter Chrome is one browser among several, so the split came naturally. Here it's tempting to write PostgreSQL's names (`pg_xact`, XID) into rung 1. Keep rung 1 at "a log written before the data". Then the chapter could later add SQLite on rung 3: its [atomic commit page](https://www.sqlite.org/atomiccommit.html) uses a rollback journal rather than WAL, which makes a useful contrast.
2. **The counterexample isn't a cache.** The rule as written ("a case where the expensive or expected step is skipped") generalized fine. A rule that said "show the warm path" would not have.
3. **The best misconception differs in kind.** In DNS it's about *where* information comes from (pushed or pulled). Here it's about *when* something happens (the log now, the data later). The refutation format handled both. It suggests that rung 2 should ask authors: "What does the reader think happens, and when?"

Nothing in the method was specific to networks. The one structural difference is that the database journey is about guarantees, not about getting somewhere. Its rejoin lines should therefore restate which promises now hold, as well as where the data is.
