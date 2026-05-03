# Requirements Document

## Introduction

Hệ thống phát hiện spoiler trong review phim tiếng Việt hiện tại sử dụng PhoBERT và chỉ đạt 63% accuracy - quá thấp cho production. Feature này nhằm cải tiến hiệu suất model lên ít nhất 75-80% accuracy thông qua việc thử nghiệm và so sánh nhiều kỹ thuật cải tiến khác nhau bao gồm: data augmentation, ensemble methods, different architectures, better preprocessing, và hyperparameter tuning.

**Bối cảnh hiện tại:**
- Dataset: 50K reviews IMDB được dịch từ EN → VI
- Model: PhoBERT (vinai/phobert-base-v2) fine-tuned cho binary classification
- Pipeline: Dịch dataset → Tiền xử lý (underthesea, stopwords) → Fine-tune PhoBERT → Đánh giá
- Kết quả: ~63% accuracy (cần cải thiện lên ít nhất 75-80%)

## Critical Constraints

**CRITICAL CONSTRAINT - Colab GPU T4 Time Limit:**
- **Execution Environment**: Google Colab with T4 GPU
- **Maximum Total Execution Time**: 3-4 hours
- **Implication**: Must prioritize high-impact, fast experiments
- **Excluded Techniques**: Extensive hyperparameter grid search, back-translation augmentation (too slow)
- **Focus Areas**: Quick preprocessing variants, 2-3 best architectures, simple augmentation (synonym/swap/delete), fast ensemble methods
- **Strategy**: Run experiments sequentially, track time per experiment, stop if approaching time limit

## Glossary

- **Spoiler_Detection_System**: Hệ thống machine learning phát hiện spoiler trong review phim tiếng Việt
- **PhoBERT_Model**: Pre-trained Vietnamese BERT model (vinai/phobert-base-v2)
- **Baseline_Model**: Model PhoBERT hiện tại đạt 63% accuracy
- **Improved_Model**: Model sau khi áp dụng các kỹ thuật cải tiến
- **Training_Pipeline**: Quy trình huấn luyện model từ data preprocessing đến evaluation
- **Evaluation_Framework**: Framework đánh giá và so sánh các model variants
- **Experiment_Tracker**: Hệ thống theo dõi và ghi lại kết quả các thí nghiệm
- **Data_Augmentation_Module**: Module tăng cường dữ liệu training
- **Ensemble_Predictor**: Module kết hợp predictions từ nhiều models
- **Hyperparameter_Optimizer**: Module tối ưu hyperparameters
- **Model_Registry**: Nơi lưu trữ và quản lý các model checkpoints
- **Performance_Metrics**: Các chỉ số đánh giá (accuracy, F1, precision, recall)
- **Colab_Time_Budget**: Maximum 3-4 hours total execution time on Google Colab T4 GPU

## Requirements

### Requirement 1: Baseline Model Reproduction

**User Story:** Là một ML engineer, tôi muốn reproduce kết quả baseline model hiện tại, để có điểm tham chiếu chính xác cho các cải tiến.

#### Acceptance Criteria

1. THE Training_Pipeline SHALL load the existing 50K Vietnamese reviews dataset
2. THE Training_Pipeline SHALL preprocess text using underthesea word tokenization and Vietnamese stopwords removal
3. THE Training_Pipeline SHALL fine-tune PhoBERT_Model with the current hyperparameters
4. THE Training_Pipeline SHALL evaluate on test set and produce Performance_Metrics
5. THE Baseline_Model SHALL achieve approximately 63% accuracy on test set (±2%)
6. THE Experiment_Tracker SHALL record all baseline metrics (accuracy, F1, precision, recall, confusion matrix)

### Requirement 2: Data Augmentation Experiments (Time-Constrained)

**User Story:** Là một ML engineer, tôi muốn thử nghiệm các kỹ thuật data augmentation nhanh, để tăng kích thước và đa dạng của training data trong giới hạn thời gian.

#### Acceptance Criteria

1. THE Data_Augmentation_Module SHALL implement synonym replacement using Vietnamese word embeddings (fast)
2. THE Data_Augmentation_Module SHALL implement random swap of word positions (fast)
3. THE Data_Augmentation_Module SHALL implement random deletion with configurable probability (fast)
4. THE Data_Augmentation_Module SHALL NOT implement back-translation augmentation (too slow for Colab_Time_Budget)
5. THE Data_Augmentation_Module SHALL NOT implement random insertion (lower priority for time constraint)
6. WHEN augmentation is applied, THE Data_Augmentation_Module SHALL preserve the original label
7. THE Training_Pipeline SHALL train models with augmented data and compare against baseline
8. THE Experiment_Tracker SHALL record augmentation strategy, execution time, and resulting Performance_Metrics
9. WHILE running experiments, THE Training_Pipeline SHALL track elapsed time and skip remaining augmentation experiments if approaching Colab_Time_Budget

### Requirement 3: Alternative Model Architectures (Prioritized Selection)

**User Story:** Là một ML engineer, tôi muốn thử nghiệm 2-3 kiến trúc model tốt nhất, để tìm architecture phù hợp trong giới hạn thời gian.

#### Acceptance Criteria

1. THE Training_Pipeline SHALL support training with PhoBERT (baseline - already tested)
2. THE Training_Pipeline SHALL support training with XLM-RoBERTa multilingual model (high priority)
3. THE Training_Pipeline SHALL support training with mBERT (multilingual BERT) (medium priority)
4. THE Training_Pipeline SHALL NOT test ViT5 or BARTpho (lower priority for Colab_Time_Budget)
5. THE Training_Pipeline SHALL train each architecture with consistent preprocessing and hyperparameters
6. THE Training_Pipeline SHALL limit training to maximum 2-3 epochs per architecture to save time
7. THE Evaluation_Framework SHALL compare all architectures using identical test set
8. THE Experiment_Tracker SHALL record architecture name, parameters count, training time, and Performance_Metrics
9. WHILE running experiments, THE Training_Pipeline SHALL track elapsed time and skip remaining architecture experiments if approaching Colab_Time_Budget

### Requirement 4: Advanced Preprocessing Techniques (Fast Variants Only)

**User Story:** Là một ML engineer, tôi muốn thử nghiệm các kỹ thuật preprocessing nhanh, để cải thiện chất lượng input data trong giới hạn thời gian.

#### Acceptance Criteria

1. THE Training_Pipeline SHALL implement preprocessing variant without stopwords removal (fast)
2. THE Training_Pipeline SHALL implement preprocessing with emoji and emoticon handling (fast)
3. THE Training_Pipeline SHALL implement preprocessing with different tokenization strategies (word-level vs subword-level) (fast)
4. THE Training_Pipeline SHALL NOT implement Vietnamese spell correction (too slow for Colab_Time_Budget)
5. THE Training_Pipeline SHALL NOT implement named entity preservation (lower priority for time constraint)
6. THE Training_Pipeline SHALL train models with each preprocessing variant
7. THE Evaluation_Framework SHALL compare preprocessing variants using Performance_Metrics
8. THE Experiment_Tracker SHALL record preprocessing configuration and execution time for each experiment
9. WHILE running experiments, THE Training_Pipeline SHALL track elapsed time and skip remaining preprocessing experiments if approaching Colab_Time_Budget

### Requirement 5: Hyperparameter Optimization (Limited Search)

**User Story:** Là một ML engineer, tôi muốn tối ưu hyperparameters quan trọng nhất, để tìm configuration tốt trong giới hạn thời gian.

#### Acceptance Criteria

1. THE Hyperparameter_Optimizer SHALL search learning rates in range [1e-5, 2e-5, 5e-5] (reduced from full range)
2. THE Hyperparameter_Optimizer SHALL search batch sizes in [16, 32] (reduced from full range)
3. THE Hyperparameter_Optimizer SHALL search number of epochs in [3, 5] (reduced from full range)
4. THE Hyperparameter_Optimizer SHALL NOT search dropout rates (use default 0.1 to save time)
5. THE Hyperparameter_Optimizer SHALL NOT search weight decay (use default 0.01 to save time)
6. THE Hyperparameter_Optimizer SHALL NOT search warmup steps (use default 500 to save time)
7. THE Hyperparameter_Optimizer SHALL use validation set for hyperparameter selection
8. THE Hyperparameter_Optimizer SHALL use random search instead of grid search to save time
9. THE Hyperparameter_Optimizer SHALL limit total trials to maximum 6-8 configurations
10. THE Hyperparameter_Optimizer SHALL record all tried configurations and their Performance_Metrics
11. THE Experiment_Tracker SHALL identify and save the best hyperparameter configuration
12. WHILE running optimization, THE Hyperparameter_Optimizer SHALL track elapsed time and stop early if approaching Colab_Time_Budget

### Requirement 6: Ensemble Methods (Fast Ensemble Only)

**User Story:** Là một ML engineer, tôi muốn kết hợp predictions từ 2-3 models tốt nhất, để cải thiện độ chính xác trong giới hạn thời gian.

#### Acceptance Criteria

1. THE Ensemble_Predictor SHALL implement voting ensemble (majority vote) (fast)
2. THE Ensemble_Predictor SHALL implement weighted voting based on validation performance (fast)
3. THE Ensemble_Predictor SHALL NOT implement stacking ensemble with meta-learner (too slow for Colab_Time_Budget)
4. THE Ensemble_Predictor SHALL combine predictions from maximum 2-3 top-performing models
5. WHEN making predictions, THE Ensemble_Predictor SHALL aggregate outputs from all member models
6. THE Evaluation_Framework SHALL compare ensemble performance against individual models
7. THE Experiment_Tracker SHALL record ensemble configuration, member models, and execution time
8. WHILE running ensemble experiments, THE Ensemble_Predictor SHALL track elapsed time and skip if approaching Colab_Time_Budget

### Requirement 7: Model Evaluation and Comparison

**User Story:** Là một ML engineer, tôi muốn đánh giá và so sánh tất cả model variants, để chọn phương pháp tốt nhất.

#### Acceptance Criteria

1. THE Evaluation_Framework SHALL compute accuracy, precision, recall, and F1-score for each model
2. THE Evaluation_Framework SHALL generate confusion matrix for each model
3. THE Evaluation_Framework SHALL compute per-class metrics (spoiler vs non-spoiler)
4. THE Evaluation_Framework SHALL use identical test set for all model comparisons
5. THE Evaluation_Framework SHALL generate comparison table ranking all models by accuracy
6. THE Evaluation_Framework SHALL generate comparison table ranking all models by F1-score
7. THE Evaluation_Framework SHALL identify models achieving ≥75% accuracy target
8. THE Experiment_Tracker SHALL export comparison results to CSV and JSON formats

### Requirement 8: Experiment Tracking and Reproducibility (Time-Aware)

**User Story:** Là một ML engineer, tôi muốn theo dõi và tái tạo các thí nghiệm, để đảm bảo tính khoa học và reproducibility trong giới hạn thời gian.

#### Acceptance Criteria

1. THE Experiment_Tracker SHALL log all hyperparameters for each experiment
2. THE Experiment_Tracker SHALL log random seeds for reproducibility
3. THE Experiment_Tracker SHALL log training time and computational resources used
4. THE Experiment_Tracker SHALL log elapsed time since experiment start
5. THE Experiment_Tracker SHALL log model architecture and configuration
6. THE Experiment_Tracker SHALL log data preprocessing steps and augmentation strategies
7. THE Experiment_Tracker SHALL save model checkpoints to Model_Registry
8. THE Experiment_Tracker SHALL generate experiment summary report with all metrics
9. WHEN an experiment completes, THE Experiment_Tracker SHALL assign unique experiment ID
10. THE Experiment_Tracker SHALL enable filtering and searching experiments by metrics or configuration
11. WHEN total elapsed time exceeds 3 hours, THE Experiment_Tracker SHALL issue warning about approaching Colab_Time_Budget
12. THE Experiment_Tracker SHALL track time remaining and recommend skipping low-priority experiments

### Requirement 8.1: Time Budget Management

**User Story:** Là một ML engineer, tôi muốn quản lý thời gian thực thi, để đảm bảo hoàn thành các thí nghiệm quan trọng nhất trong Colab_Time_Budget.

#### Acceptance Criteria

1. THE Spoiler_Detection_System SHALL track total elapsed time from experiment start
2. THE Spoiler_Detection_System SHALL estimate remaining time based on completed experiments
3. WHEN elapsed time exceeds 2.5 hours, THE Spoiler_Detection_System SHALL skip low-priority experiments
4. WHEN elapsed time exceeds 3 hours, THE Spoiler_Detection_System SHALL skip all remaining experiments except final evaluation
5. THE Spoiler_Detection_System SHALL prioritize experiments in order: baseline reproduction → top 2 architectures → fast augmentation → fast preprocessing → limited hyperparameter search → simple ensemble
6. THE Spoiler_Detection_System SHALL save all intermediate results before time limit
7. THE Spoiler_Detection_System SHALL generate partial report if time budget is exhausted
8. THE Experiment_Tracker SHALL log which experiments were skipped due to time constraints

### Requirement 9: Best Model Selection and Validation

**User Story:** Là một ML engineer, tôi muốn chọn và validate model tốt nhất, để đảm bảo đạt target performance trước khi deploy.

#### Acceptance Criteria

1. THE Evaluation_Framework SHALL identify the model with highest accuracy on test set
2. THE Evaluation_Framework SHALL identify the model with highest F1-score on test set
3. THE Evaluation_Framework SHALL verify selected model achieves ≥75% accuracy
4. IF no model achieves ≥75% accuracy, THEN THE Evaluation_Framework SHALL recommend the top-3 models and suggest further improvements
5. THE Evaluation_Framework SHALL perform statistical significance testing between top models
6. THE Evaluation_Framework SHALL generate detailed error analysis for the best model
7. THE Model_Registry SHALL save the best model with metadata and performance metrics
8. THE Evaluation_Framework SHALL generate deployment recommendation report

### Requirement 10: Documentation and Reporting

**User Story:** Là một ML engineer, tôi muốn tài liệu hóa toàn bộ quá trình thí nghiệm, để team có thể hiểu và tiếp tục cải tiến.

#### Acceptance Criteria

1. THE Spoiler_Detection_System SHALL generate experiment summary document listing all techniques tried
2. THE Spoiler_Detection_System SHALL generate performance comparison charts (bar charts, line plots)
3. THE Spoiler_Detection_System SHALL generate detailed report for each major technique category (augmentation, architectures, preprocessing, hyperparameters, ensemble)
4. THE Spoiler_Detection_System SHALL document the best performing configuration with full details
5. THE Spoiler_Detection_System SHALL provide recommendations for future improvements
6. THE Spoiler_Detection_System SHALL include code examples for reproducing best results
7. THE Spoiler_Detection_System SHALL generate README with setup instructions and usage examples
8. THE Spoiler_Detection_System SHALL export all reports in both Markdown and HTML formats
