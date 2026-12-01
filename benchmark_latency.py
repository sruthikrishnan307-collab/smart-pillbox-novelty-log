import hashlib
import time
import matplotlib.pyplot as plt
from datetime import datetime

def benchmark_sha256_chain(num_entries):
    prev_hash = "0" * 64
    start_time = time.perf_counter()

    for i in range(1, num_entries + 1):
        timestamp = datetime.now().isoformat()
        payload = f"{prev_hash}|{timestamp}|COMP-{(i%7)+1}|DOSE_VERIFIED|0.45|Routine check"
        prev_hash = hashlib.sha256(payload.encode()).hexdigest()

    total_time_ms = (time.perf_counter() - start_time) * 1000.0
    avg_per_entry_ms = total_time_ms / num_entries
    return total_time_ms, avg_per_entry_ms

# Run 50 warmup iterations so Python/CPU cache is stabilized
benchmark_sha256_chain(50)

chain_lengths = [10, 50, 100, 250, 500, 1000]
total_times = []
per_entry_times = []

print("\n=== EMPIRICAL SHA-256 NOVELTY LOG BENCHMARK ===")
for n in chain_lengths:
    # Average over 20 runs per batch size for clean empirical stability
    runs_total = []
    runs_avg = []
    for _ in range(20):
        t_tot, t_avg = benchmark_sha256_chain(n)
        runs_total.append(t_tot)
        runs_avg.append(t_avg)

    mean_tot = sum(runs_total) / len(runs_total)
    mean_avg = sum(runs_avg) / len(runs_avg)
    total_times.append(mean_tot)
    per_entry_times.append(mean_avg)
    print(f"Chain Length: {n:4d} | Total Batch Time: {mean_tot:6.3f} ms | Avg Per Entry: {mean_avg:.5f} ms")

# Plot and overwrite logging_latency.png with real empirical data
fig, ax = plt.subplots(figsize=(7, 4.2), dpi=300)
ax.plot(chain_lengths, total_times, marker='o', linewidth=2.2, color='#15803d', label='Measured Batch Execution Time (ms)')

for x, y in zip(chain_lengths, total_times):
    ax.annotate(f"{y:.2f} ms", (x, y), textcoords="offset points", xytext=(0, 8), ha='center', fontsize=8)

ax.set_xlabel('Cumulative Novelty Log Entries (N)', fontweight='bold')
ax.set_ylabel('Total Hash-Chain Execution Time (ms)', fontweight='bold')
ax.set_title('Empirical SHA-256 Novelty Log Execution Latency (Measured)', fontweight='bold')
ax.set_ylim(0, max(total_times) * 1.25)
ax.grid(True, linestyle='--', alpha=0.5)
ax.legend(loc='upper left')
plt.tight_layout()
plt.savefig('logging_latency.png')
print("\nUpdated logging_latency.png with your real measured hardware numbers!")