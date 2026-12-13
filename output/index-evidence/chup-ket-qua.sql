\set ON_ERROR_STOP on
\pset pager off
\pset format aligned
\pset border 1
\pset null NULL
SELECT current_database() AS db_name, to_char(clock_timestamp(), 'YYYYMMDD-HH24MISS-US') AS run_id \gset
\set log_file '/home/duypy/Documents/MySource/SoulSpace/output/index-evidence/' :db_name '-' :run_id '-full.txt'
\o :log_file
\i /home/duypy/Documents/MySource/SoulSpace/docs/index/compare-index.sql
\o
\echo
\echo ===== KET QUA DO INDEX - DON VI ms =====
SELECT current_database() AS database_name, current_user AS measured_by;
SELECT query_name AS query, count(*) AS samples,
       min(actual_rows) AS rows_min, max(actual_rows) AS rows_max,
       round((percentile_cont(0.50) WITHIN GROUP (ORDER BY execution_ms))::numeric, 4) AS p50_ms,
       round((percentile_disc(0.95) WITHIN GROUP (ORDER BY execution_ms))::numeric, 4) AS p95_ms,
       round((percentile_cont(0.50) WITHIN GROUP (ORDER BY planning_ms))::numeric, 4) AS plan_p50_ms
FROM pg_temp.index_benchmark_results
GROUP BY query_name ORDER BY query_name;
\echo
\echo Moi query: 5 warmup + 60 mau do. Chi so tren la Execution Time va Planning Time.
\echo Ket qua day du, UUID, buffers va tung mau da luu tai:
\echo :log_file
