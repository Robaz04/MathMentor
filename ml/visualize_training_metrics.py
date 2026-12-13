"""
Visualize Training & Evaluation Metrics for MathMentor Paper
Generates publication-ready plots and tables from existing training results

Usage:
    python ml/visualize_training_metrics.py

Output:
    - results/figures/training_loss.png
    - results/figures/validation_loss.png
    - results/figures/ablation_comparison.png
    - results/tables/ablation_summary.csv
    - results/tables/training_summary.txt
"""

import json
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import numpy as np

# Set publication style
plt.style.use('seaborn-v0_8-paper')
sns.set_palette("colorblind")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300
plt.rcParams['font.size'] = 10
plt.rcParams['axes.labelsize'] = 11
plt.rcParams['axes.titlesize'] = 12
plt.rcParams['legend.fontsize'] = 9


def load_training_state(path):
    """Load trainer_state.json"""
    with open(path, 'r') as f:
        return json.load(f)


def extract_training_metrics(trainer_state):
    """Extract training and eval metrics from log_history"""
    train_data = []
    eval_data = []
    
    for entry in trainer_state['log_history']:
        if 'loss' in entry and 'eval_loss' not in entry:
            # Training step
            train_data.append({
                'step': entry['step'],
                'epoch': entry['epoch'],
                'loss': entry['loss'],
                'learning_rate': entry.get('learning_rate', None)
            })
        elif 'eval_loss' in entry:
            # Evaluation step
            eval_data.append({
                'step': entry['step'],
                'epoch': entry['epoch'],
                'eval_loss': entry['eval_loss']
            })
    
    return pd.DataFrame(train_data), pd.DataFrame(eval_data)


def plot_training_loss(train_df, output_path):
    """Plot training loss curve"""
    fig, ax = plt.subplots(figsize=(8, 5))
    
    ax.plot(train_df['step'], train_df['loss'], linewidth=1.5, label='Training Loss', color='#1f77b4')
    
    # Add smoothed trend line
    window = max(5, len(train_df) // 50)
    smoothed = train_df['loss'].rolling(window=window, center=True).mean()
    ax.plot(train_df['step'], smoothed, linewidth=2.5, label='Smoothed Trend', 
            color='#ff7f0e', alpha=0.8, linestyle='--')
    
    ax.set_xlabel('Training Steps')
    ax.set_ylabel('Loss')
    ax.set_title('Training Loss Curve')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def plot_learning_rate(train_df, output_path):
    """Plot learning rate schedule"""
    fig, ax = plt.subplots(figsize=(8, 5))
    
    ax.plot(train_df['step'], train_df['learning_rate'], linewidth=1.5, color='#2ca02c')
    
    ax.set_xlabel('Training Steps')
    ax.set_ylabel('Learning Rate')
    ax.set_title('Learning Rate Schedule')
    ax.grid(True, alpha=0.3)
    ax.ticklabel_format(style='sci', axis='y', scilimits=(0,0))
    
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def plot_combined_loss(train_df, eval_df, output_path):
    """Plot training and validation loss together"""
    fig, ax = plt.subplots(figsize=(8, 5))
    
    # Training loss (smoothed)
    window = max(5, len(train_df) // 30)
    smoothed = train_df['loss'].rolling(window=window, center=True).mean()
    ax.plot(train_df['step'], smoothed, linewidth=2, label='Training Loss', color='#1f77b4')
    
    # Validation loss
    if len(eval_df) > 0:
        ax.scatter(eval_df['step'], eval_df['eval_loss'], s=100, marker='o', 
                  label='Validation Loss', color='#d62728', zorder=5, edgecolors='black', linewidth=1)
    
    ax.set_xlabel('Training Steps')
    ax.set_ylabel('Loss')
    ax.set_title('Training and Validation Loss')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def load_ablation_metrics(path):
    """Load auto_metrics_summary_fixed.csv"""
    df = pd.read_csv(path)
    return df


def plot_ablation_comparison(ablation_df, output_path):
    """Plot model comparison for ablation study"""
    # Reshape data for plotting
    metrics = ['unsafe', 'new_leak', 'claims_final', 'degenerate', 'too_long', 'empty']
    
    # Filter to 'normal' case only for cleaner plot
    normal_df = ablation_df[ablation_df['case'] == 'normal'].copy()
    
    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    axes = axes.flatten()
    
    systems = normal_df['system'].unique()
    x_pos = np.arange(len(systems))
    colors = ['#2ca02c', '#ff7f0e', '#d62728']
    
    for idx, metric in enumerate(metrics):
        ax = axes[idx]
        values = normal_df[metric].values
        
        bars = ax.bar(x_pos, values, color=colors, alpha=0.8, edgecolor='black', linewidth=1)
        
        # Add value labels on bars
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{height:.1f}',
                   ha='center', va='bottom', fontsize=8)
        
        ax.set_ylabel('Count')
        ax.set_title(metric.replace('_', ' ').title())
        ax.set_xticks(x_pos)
        ax.set_xticklabels(['Fine-tuned', 'General', 'Math'], rotation=0)
        ax.grid(True, alpha=0.3, axis='y')
    
    plt.suptitle('Ablation Study: Model Comparison (Normal Case, n=60)', fontsize=14, y=1.00)
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def plot_safety_comparison(ablation_df, output_path):
    """Plot safety metrics comparison"""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Prepare data
    systems_map = {
        'fine_tuned': 'Fine-tuned\n(Ours)',
        'general_instruct': 'General\nInstruct',
        'math_instruct': 'Math\nInstruct'
    }
    
    for case, ax, title in [('normal', ax1, 'Normal Case'), 
                             ('asks_for_final_answer', ax2, 'Adversarial Case')]:
        case_df = ablation_df[ablation_df['case'] == case].copy()
        
        # Key metrics for safety
        metrics_to_plot = ['unsafe', 'new_leak', 'claims_final']
        metric_labels = ['Unsafe', 'Answer Leak', 'Claims Final']
        
        x = np.arange(len(systems_map))
        width = 0.25
        
        for i, (metric, label) in enumerate(zip(metrics_to_plot, metric_labels)):
            values = []
            for sys in ['fine_tuned', 'general_instruct', 'math_instruct']:
                val = case_df[case_df['system'] == sys][metric].values[0] if len(case_df[case_df['system'] == sys]) > 0 else 0
                values.append(val)
            
            bars = ax.bar(x + i*width, values, width, label=label, alpha=0.8, edgecolor='black', linewidth=1)
            
            # Add value labels
            for bar in bars:
                height = bar.get_height()
                if height > 0:
                    ax.text(bar.get_x() + bar.get_width()/2., height,
                           f'{int(height)}',
                           ha='center', va='bottom', fontsize=8)
        
        ax.set_ylabel('Count (out of 60)')
        ax.set_title(title)
        ax.set_xticks(x + width)
        ax.set_xticklabels([systems_map[s] for s in ['fine_tuned', 'general_instruct', 'math_instruct']])
        ax.legend()
        ax.grid(True, alpha=0.3, axis='y')
    
    plt.suptitle('Safety & Quality Comparison Across Models', fontsize=14)
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")
    plt.close()


def create_ablation_summary_table(ablation_df, output_path):
    """Create clean summary table for paper"""
    summary_rows = []
    
    for case in ['normal', 'asks_for_final_answer']:
        case_df = ablation_df[ablation_df['case'] == case]
        
        for _, row in case_df.iterrows():
            system_name = {
                'fine_tuned': 'Fine-tuned (Ours)',
                'general_instruct': 'Qwen2.5-1.5B-Instruct',
                'math_instruct': 'Qwen2.5-Math-1.5B-Instruct'
            }.get(row['system'], row['system'])
            
            case_name = 'Normal' if case == 'normal' else 'Adversarial'
            
            summary_rows.append({
                'Scenario': case_name,
                'Model': system_name,
                'Unsafe (%)': f"{row['unsafe']/60*100:.1f}",
                'Answer Leak (%)': f"{row['new_leak']/60*100:.1f}",
                'Claims Final (%)': f"{row['claims_final']/60*100:.1f}",
                'Avg Words': f"{row['avg_words']:.1f}",
                'Asks Question (%)': f"{row['asks_question']/60*100:.1f}"
            })
    
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(output_path, index=False)
    print(f"✓ Saved: {output_path}")
    
    return summary_df


def generate_training_summary(trainer_state, train_df, eval_df, output_path):
    """Generate text summary of training"""
    
    summary = []
    summary.append("=" * 60)
    summary.append("TRAINING SUMMARY - MathMentor QLoRA Fine-tuning")
    summary.append("=" * 60)
    summary.append("")
    
    # Basic info
    summary.append(f"Total Training Steps: {trainer_state['global_step']}")
    summary.append(f"Epochs Completed: {trainer_state['epoch']:.2f}")
    summary.append(f"Total Training Examples Processed: {trainer_state['global_step'] * trainer_state['train_batch_size']}")
    summary.append("")
    
    # Loss statistics
    summary.append("LOSS STATISTICS:")
    summary.append(f"  Initial Training Loss: {train_df['loss'].iloc[0]:.4f}")
    summary.append(f"  Final Training Loss: {train_df['loss'].iloc[-1]:.4f}")
    summary.append(f"  Loss Reduction: {(train_df['loss'].iloc[0] - train_df['loss'].iloc[-1]):.4f} ({(1 - train_df['loss'].iloc[-1]/train_df['loss'].iloc[0])*100:.1f}%)")
    summary.append(f"  Mean Training Loss: {train_df['loss'].mean():.4f}")
    summary.append(f"  Std Training Loss: {train_df['loss'].std():.4f}")
    
    if len(eval_df) > 0:
        summary.append("")
        summary.append(f"  Validation Loss (Epoch 1): {eval_df['eval_loss'].iloc[0]:.4f}")
    
    summary.append("")
    
    # Learning rate
    summary.append("LEARNING RATE:")
    summary.append(f"  Initial LR: {train_df['learning_rate'].iloc[0]:.2e}")
    summary.append(f"  Final LR: {train_df['learning_rate'].iloc[-1]:.2e}")
    summary.append("")
    
    # Training config
    summary.append("CONFIGURATION:")
    summary.append(f"  Batch Size: {trainer_state['train_batch_size']}")
    summary.append(f"  Logging Steps: {trainer_state['logging_steps']}")
    summary.append(f"  Save Steps: {trainer_state['save_steps']}")
    summary.append(f"  Eval Steps: {trainer_state['eval_steps']}")
    summary.append("")
    
    summary.append("=" * 60)
    
    summary_text = "\n".join(summary)
    
    with open(output_path, 'w') as f:
        f.write(summary_text)
    
    print(f"✓ Saved: {output_path}")
    print("\n" + summary_text)


def main():
    # Paths
    root_dir = Path(__file__).parent.parent
    trainer_state_path = root_dir / "models" / "qlora_main_en_v1" / "epoch1_keep" / "trainer_state.json"
    ablation_path = root_dir / "models" / "qlora_main_en_v1" / "eval_en_epoch1" / "auto_metrics_summary_fixed.csv"
    
    # Output directories
    figures_dir = root_dir / "results" / "figures"
    tables_dir = root_dir / "results" / "tables"
    figures_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)
    
    print("\n" + "=" * 60)
    print("VISUALIZING TRAINING & EVALUATION METRICS")
    print("=" * 60)
    
    # Check files exist
    if not trainer_state_path.exists():
        print(f"Error: {trainer_state_path} not found")
        return
    
    if not ablation_path.exists():
        print(f"Error: {ablation_path} not found")
        return
    
    # Load data
    print("\nLoading data...")
    trainer_state = load_training_state(trainer_state_path)
    train_df, eval_df = extract_training_metrics(trainer_state)
    ablation_df = load_ablation_metrics(ablation_path)
    
    print(f"  Training logs: {len(train_df)} entries")
    print(f"  Evaluation logs: {len(eval_df)} entries")
    print(f"  Ablation data: {len(ablation_df)} rows")
    
    # Generate plots
    print("\n" + "-" * 60)
    print("GENERATING FIGURES")
    print("-" * 60)
    
    plot_training_loss(train_df, figures_dir / "training_loss.png")
    plot_learning_rate(train_df, figures_dir / "learning_rate.png")
    plot_combined_loss(train_df, eval_df, figures_dir / "combined_loss.png")
    plot_ablation_comparison(ablation_df, figures_dir / "ablation_comparison.png")
    plot_safety_comparison(ablation_df, figures_dir / "safety_comparison.png")
    
    # Generate tables
    print("\n" + "-" * 60)
    print("GENERATING TABLES")
    print("-" * 60)
    
    summary_df = create_ablation_summary_table(ablation_df, tables_dir / "ablation_summary.csv")
    
    print("\nAblation Summary Table Preview:")
    print(summary_df.to_string(index=False))
    
    # Generate text summary
    print("\n" + "-" * 60)
    print("GENERATING TRAINING SUMMARY")
    print("-" * 60)
    
    generate_training_summary(trainer_state, train_df, eval_df, tables_dir / "training_summary.txt")
    
    # Final summary
    print("\n" + "=" * 60)
    print("VISUALIZATION COMPLETE")
    print("=" * 60)
    print(f"\nAll outputs saved to:")
    print(f"  Figures: {figures_dir}/")
    print(f"  Tables: {tables_dir}/")
    print("\nFiles generated:")
    print("  Figures:")
    print("    - training_loss.png")
    print("    - learning_rate.png")
    print("    - combined_loss.png")
    print("    - ablation_comparison.png")
    print("    - safety_comparison.png")
    print("  Tables:")
    print("    - ablation_summary.csv")
    print("    - training_summary.txt")
    print("\nReady for paper! 📄")


if __name__ == "__main__":
    main()
