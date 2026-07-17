from datetime import datetime


def compute_metrics(all_preds, all_labels, positive='ai'):
    tp = sum(1 for p, l in zip(all_preds, all_labels) if p == positive and l == positive)
    fp = sum(1 for p, l in zip(all_preds, all_labels) if p == positive and l != positive)
    tn = sum(1 for p, l in zip(all_preds, all_labels) if p != positive and l != positive)
    fn = sum(1 for p, l in zip(all_preds, all_labels) if p != positive and l == positive)
    total = len(all_preds)
    correct = tp + tn
    accuracy = correct / total if total > 0 else 0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    return {
        'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn,
        'total': total, 'correct': correct,
        'accuracy': accuracy, 'precision': precision, 'recall': recall, 'f1': f1,
    }


def generate_report(metrics, verdict_counts, args, timestamp, save_file_dir):
    end_timestamp = datetime.now().strftime("%Y-%m-%d_%H:%M:%S")
    report_lines = [
        "=" * 60,
        "MAD Detection Debate Report",
        "=" * 60,
        "",
        "Configuration:",
        f"  data_source: {args.data_source}",
        f"  model: {args.model_name}",
        f"  temperature: {args.temperature}",
        f"  max_round: {args.max_round}",
        f"  max_samples: {args.max_samples}",
        f"  actual_samples: {metrics['total']}",
        f"  num_players: 3",
        f"  run_start: {timestamp}",
        f"  run_end: {end_timestamp}",
        "",
        "=" * 60,
        "Results Summary:",
        "=" * 60,
        f"Total samples processed: {metrics['total']}",
        "",
        "Verdict Distribution:",
    ]
    for v, c in sorted(verdict_counts.items(), key=lambda kv: str(kv[0])):
        label_v = v if v else "(empty)"
        report_lines.append(f"  {label_v}: {c}")
    report_lines += [
        "",
        f"Correct predictions: {metrics['correct']}/{metrics['total']} ({metrics['accuracy']:.2%})",
        "",
        "=" * 60,
        "Evaluation Metrics (positive class = ai):",
        "=" * 60,
        f"  accuracy:  {metrics['accuracy']:.4f}",
        f"  precision: {metrics['precision']:.4f}",
        f"  recall:    {metrics['recall']:.4f}",
        f"  f1:        {metrics['f1']:.4f}",
        f"  tp: {metrics['tp']}",
        f"  fp: {metrics['fp']}",
        f"  tn: {metrics['tn']}",
        f"  fn: {metrics['fn']}",
    ]
    report_path = f"{save_file_dir}/summary_report.txt"
    with open(report_path, 'w') as f:
        f.write("\n".join(report_lines) + "\n")
    return report_path
