import matplotlib.pyplot as plt
import numpy as np

# Graph 1: Adherence Detection Accuracy Across Pill Types
categories = ['Standard Tablets\n(450 mg)', 'Coated Caplets\n(600 mg)', 'Softgel Capsules\n(300 mg)', 'Micro-Tablets\n(60 mg)']
timer_only = [62.0, 64.5, 60.0, 58.5]
ir_sensor = [91.5, 89.0, 82.0, 76.5]
proposed_dual = [99.2, 99.0, 98.4, 96.8]

x = np.arange(len(categories))
width = 0.25

fig, ax = plt.subplots(figsize=(7, 4.2), dpi=300)
ax.bar(x - width, timer_only, width, label='RTC Timer-Only Box', color='#94a3b8')
ax.bar(x, ir_sensor, width, label='IR Optical Pillbox', color='#38bdf8')
ax.bar(x + width, proposed_dual, width, label='Proposed (Hall + Load Cell)', color='#1d4ed8')

ax.set_ylabel('True Intake Verification Accuracy (%)', fontweight='bold')
ax.set_title('Intake Verification Accuracy Across Medication Geometries (N=500 Trials)', fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels(categories)
ax.set_ylim(40, 108)
ax.legend(loc='lower right')
ax.grid(axis='y', linestyle='--', alpha=0.5)
plt.tight_layout()
plt.savefig('accuracy_comparison.png')

# Graph 2: SHA-256 Novelty Log Overhead vs Payload Size
log_entries = [10, 50, 100, 250, 500, 1000]
hash_time_ms = [0.42, 0.45, 0.48, 0.51, 0.55, 0.61]
blockchain_ms = [180, 195, 210, 245, 290, 340]

fig, ax = plt.subplots(figsize=(7, 4.2), dpi=300)
ax.plot(log_entries, hash_time_ms, marker='o', linewidth=2.2, color='#15803d', label='Proposed Local SHA-256 Chain (ms)')
ax.set_xlabel('Cumulative Novelty Log Entries', fontweight='bold')
ax.set_ylabel('Logging Execution Latency (ms)', fontweight='bold')
ax.set_title('Edge Cryptographic Logging Latency vs. Log Chain Length', fontweight='bold')
ax.set_ylim(0, 1.2)
ax.grid(True, linestyle='--', alpha=0.5)
ax.legend()
plt.tight_layout()
plt.savefig('logging_latency.png')
print("Saved accuracy_comparison.png and logging_latency.png successfully!")