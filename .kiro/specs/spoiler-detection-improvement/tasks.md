# Implementation Plan: Spoiler Detection Improvement

## Overview

This implementation plan breaks down the spoiler detection improvement feature into discrete coding tasks optimized for **Google Colab T4 GPU with 3-4 hour time budget**. The goal is to systematically improve the Vietnamese movie review spoiler detection system from its current 63% accuracy baseline to a target of 75-80% accuracy through high-impact, time-efficient experiments.

**Time Management Strategy:**
- Track elapsed time throughout execution
- Prioritize experiments by impact/time ratio
- Skip low-priority experiments if approaching time limit
- Save intermediate results frequently
- Limit epochs to 2-3 per experiment
- Focus on 2-3 best architectures only

## Tasks

- [-] 1. Set up time-aware experiment infrastructure (Est: 15 min)
  - Create directory structure for the ML experimentation framework
  - Install dependencies (transformers, torch, pandas, scikit-learn, underthesea)
  - Implement TimeTracker class to monitor elapsed time and estimate remaining time
  - Implement ExperimentTracker with time logging and early stopping logic
  - Set up logging configuration with timestamps and time remaining warnings
  - Create configuration for time budget (MAX_TIME = 3.5 hours, WARNING_TIME = 3 hours)
  - _Requirements: 8.1.1, 8.1.2, 8.1.3, 8.1.4, 8.1.5_

- [ ]* 1.1 Write unit tests for time tracking
  - Test TimeTracker elapsed time calculation
  - Test early stopping logic
  - _Requirements: 8.1.1_

- [~] 2. Implement data loading and baseline preprocessing (Est: 10 min)
  - [~] 2.1 Create DataLoader class
    - Implement `load_dataset` to load the 50K Vietnamese reviews dataset
    - Implement stratified train/val/test split (80/10/10)
    - Implement `get_class_distribution` method
    - _Requirements: 1.1, 1.2_

  - [~] 2.2 Create PreprocessingPipeline class with baseline configuration
    - Implement text cleaning (remove URLs, HTML tags, special characters)
    - Implement Vietnamese word tokenization using underthesea
    - Implement Vietnamese stopwords removal
    - Implement `process_batch` for efficient batch processing
    - _Requirements: 1.2_

  - [ ]* 2.3 Write unit tests for data loading and preprocessing
    - Test dataset loading and splitting
    - Test text cleaning and tokenization
    - _Requirements: 1.1, 1.2_

- [~] 3. Implement experiment tracking with time awareness (Est: 10 min)
  - [~] 3.1 Create ExperimentTracker class
    - Implement `start_experiment` with start time logging
    - Implement `log_metrics` with elapsed time tracking
    - Implement `check_time_budget` to warn when approaching limit
    - Implement `should_skip_experiment` to decide if experiment should be skipped
    - Store experiment records with unique IDs and timestamps
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.1.1, 8.1.11, 8.1.12_

  - [~] 3.2 Create ModelRegistry class
    - Implement `register_model` and `load_model` methods
    - Store model checkpoints with metadata
    - _Requirements: 8.6_

  - [ ]* 3.3 Write unit tests for experiment tracking
    - Test experiment creation and time logging
    - Test time budget warnings
    - _Requirements: 8.1, 8.1.11_

- [~] 4. Implement baseline model training and reproduction (Est: 20-25 min)
  - [~] 4.1 Create ModelFactory class
    - Implement `create_model` for PhoBERT (vinai/phobert-base-v2)
    - Implement `get_tokenizer` for PhoBERT
    - _Requirements: 1.3_

  - [~] 4.2 Create TrainingPipeline class with time tracking
    - Implement training loop with early stopping (patience=2 to save time)
    - Implement mixed precision training (fp16=True)
    - Limit to maximum 3 epochs for baseline
    - Add time tracking and logging after each epoch
    - Implement checkpoint saving
    - _Requirements: 1.3, 1.4, 8.1.3_

  - [~] 4.3 Run baseline reproduction experiment
    - Load dataset and apply baseline preprocessing
    - Fine-tune PhoBERT with hyperparameters (lr=2e-5, batch=16, epochs=3)
    - Evaluate on test set and log metrics
    - Verify baseline achieves ~63% accuracy (±2%)
    - Log total training time
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 8.1.3_

  - [ ]* 4.4 Write unit tests for model factory
    - Test PhoBERT model creation
    - Test model forward pass
    - _Requirements: 1.3_

- [~] 5. Checkpoint - Verify baseline and check time (Est: 2 min)
  - Verify baseline model achieves ~63% accuracy
  - Check elapsed time (should be ~45-50 minutes)
  - Ensure time tracker is working correctly
  - Ask the user if questions arise

- [~] 6. Implement fast data augmentation (Est: 30-35 min total)
  - [~] 6.1 Create DataAugmentationModule class (FAST techniques only)
    - Implement `synonym_replace` using Vietnamese word embeddings (fast)
    - Implement `random_swap` for word position swapping (fast)
    - Implement `random_delete` with configurable probability (fast)
    - Skip back-translation (too slow for time budget)
    - Skip random insertion (lower priority)
    - Implement `augment_dataset` that preserves labels
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [~] 6.2 Run augmentation experiments
    - Test synonym replacement augmentation (augmentation_factor=0.3)
    - Train model with augmented data (2-3 epochs max)
    - Compare against baseline
    - Log execution time
    - Skip if elapsed time > 2.5 hours
    - _Requirements: 2.7, 2.8, 2.9_

  - [ ]* 6.3 Write unit tests for data augmentation
    - Test that augmentation preserves labels
    - Test each augmentation technique
    - _Requirements: 2.6_

- [~] 7. Implement alternative model architectures (PRIORITIZED) (Est: 40-50 min total)
  - [~] 7.1 Extend ModelFactory to support top 2-3 architectures
    - Add support for XLM-RoBERTa (xlm-roberta-base) - HIGH PRIORITY
    - Add support for mBERT (bert-base-multilingual-cased) - MEDIUM PRIORITY
    - Skip ViT5 and BARTpho (lower priority for time budget)
    - Implement architecture-specific tokenizers
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

  - [~] 7.2 Run architecture comparison experiments
    - Train XLM-RoBERTa with baseline preprocessing (2-3 epochs max)
    - Train mBERT with baseline preprocessing (2-3 epochs max)
    - Evaluate all architectures on identical test set
    - Log architecture name, parameter count, training time
    - Skip remaining architectures if elapsed time > 2.5 hours
    - _Requirements: 3.5, 3.6, 3.7, 3.8, 3.9_

  - [ ]* 7.3 Write unit tests for alternative architectures
    - Test each architecture model creation
    - Test architecture-specific tokenizers
    - _Requirements: 3.1, 3.2, 3.3_

- [~] 8. Checkpoint - Review architecture experiments and time (Est: 2 min)
  - Review architecture comparison results
  - Check elapsed time (should be ~2-2.5 hours)
  - Decide whether to continue with preprocessing or skip to hyperparameter tuning
  - Ask the user if questions arise

- [~] 9. Implement fast preprocessing variants (Est: 20-25 min total)
  - [~] 9.1 Extend PreprocessingPipeline with fast variants
    - Implement preprocessing without stopwords removal (fast)
    - Implement emoji and emoticon handling (convert to text) (fast)
    - Skip Vietnamese spell correction (too slow for time budget)
    - Skip named entity preservation (lower priority)
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

  - [~] 9.2 Run preprocessing comparison experiments
    - Train model without stopwords removal (2 epochs)
    - Train model with emoji handling (2 epochs)
    - Compare preprocessing strategies
    - Skip if elapsed time > 2.5 hours
    - _Requirements: 4.6, 4.7, 4.8, 4.9_

  - [ ]* 9.3 Write unit tests for preprocessing variants
    - Test emoji handling
    - Test preprocessing without stopwords
    - _Requirements: 4.1, 4.2_

- [~] 10. Implement limited hyperparameter optimization (Est: 30-40 min)
  - [~] 10.1 Create HyperparameterOptimizer class with reduced search space
    - Define search space for learning rate [1e-5, 2e-5, 5e-5] (reduced)
    - Define search space for batch size [16, 32] (reduced)
    - Define search space for epochs [3, 5] (reduced)
    - Skip dropout, weight decay, warmup steps (use defaults to save time)
    - Implement random search strategy (faster than grid search)
    - Limit to maximum 6-8 trials
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 5.7, 5.8, 5.9_

  - [~] 10.2 Run hyperparameter optimization on best architecture
    - Run random search with 6-8 configurations
    - Use validation set for selection
    - Record all configurations and metrics
    - Stop early if elapsed time > 3 hours
    - _Requirements: 5.8, 5.9, 5.10, 5.11, 5.12_

  - [ ]* 10.3 Write unit tests for hyperparameter optimization
    - Test search space definition
    - Test random search strategy
    - _Requirements: 5.7, 5.9_

- [~] 11. Checkpoint - Review hyperparameter optimization and time (Est: 2 min)
  - Review hyperparameter search results
  - Check elapsed time (should be ~3-3.5 hours)
  - Decide whether to run ensemble or skip to final evaluation
  - Ask the user if questions arise

- [~] 12. Implement evaluation framework (Est: 10 min)
  - [~] 12.1 Create EvaluationFramework class
    - Implement `evaluate_model` to compute accuracy, precision, recall, F1-score
    - Implement `generate_confusion_matrix` method
    - Implement per-class metrics computation
    - Implement `compare_models` to rank models by performance
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6_

  - [~] 12.2 Create model comparison script
    - Generate comparison table ranking all models by accuracy and F1-score
    - Identify models achieving ≥75% accuracy target
    - Export comparison results to CSV and JSON formats
    - _Requirements: 7.5, 7.6, 7.7, 7.8_

  - [ ]* 12.3 Write unit tests for evaluation framework
    - Test accuracy and F1 score computation
    - Test confusion matrix generation
    - _Requirements: 7.1, 7.2, 7.3_

- [~] 13. Implement simple ensemble methods (Est: 15-20 min)
  - [~] 13.1 Create EnsemblePredictor class (FAST methods only)
    - Implement `voting_ensemble` for majority voting (fast)
    - Implement `weighted_voting_ensemble` based on validation performance (fast)
    - Skip stacking ensemble with meta-learner (too slow for time budget)
    - Implement `predict` method to aggregate predictions
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [~] 13.2 Run ensemble experiments
    - Combine predictions from top 2-3 models
    - Compare voting vs weighted voting
    - Evaluate ensemble performance
    - Skip if elapsed time > 3.5 hours
    - _Requirements: 6.4, 6.5, 6.6, 6.7, 6.8_

  - [ ]* 13.3 Write unit tests for ensemble methods
    - Test voting ensemble logic
    - Test weighted voting
    - _Requirements: 6.1, 6.2_

- [~] 14. Checkpoint - Review ensemble experiments and final time check (Est: 2 min)
  - Review ensemble comparison results
  - Check elapsed time (should be ~3.5-3.8 hours)
  - Prepare for final model selection
  - Ask the user if questions arise

- [~] 15. Perform final model selection and validation (Est: 10 min)
  - [~] 15.1 Run best model selection
    - Identify model with highest accuracy on test set
    - Identify model with highest F1-score on test set
    - Verify selected model achieves ≥75% accuracy
    - If no model achieves ≥75%, recommend top-3 models and suggest improvements
    - _Requirements: 9.1, 9.2, 9.3, 9.4_

  - [~] 15.2 Generate error analysis
    - Analyze misclassified samples by category
    - Identify patterns in errors
    - _Requirements: 9.6_

  - [~] 15.3 Save best model to registry
    - Register best model with metadata and performance metrics
    - Generate deployment recommendation report
    - _Requirements: 9.7, 9.8_

- [~] 16. Generate documentation and reports (Est: 10 min)
  - [~] 16.1 Create experiment summary report
    - List all techniques tried with execution times
    - Generate performance comparison charts
    - Document best performing configuration
    - Note which experiments were skipped due to time constraints
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 8.1.8_

  - [~] 16.2 Create deployment documentation
    - Provide recommendations for future improvements
    - Include code examples for reproducing best results
    - Generate README with setup instructions
    - Export reports in Markdown format
    - _Requirements: 10.5, 10.6, 10.7, 10.8_

- [~] 17. Final checkpoint - Complete validation (Est: 2 min)
  - Verify best model meets target performance or document gap
  - Review all documentation
  - Generate final time report showing total elapsed time and time per experiment
  - Ask the user if questions arise

## Notes

- **Time Budget**: Maximum 3-4 hours on Google Colab T4 GPU
- **Time Estimates**: Each task includes estimated time; total ~3.5-4 hours
- **Priority Order**: Baseline → Architectures → Augmentation → Preprocessing → Hyperparameters → Ensemble
- **Early Stopping**: Skip low-priority experiments if approaching time limit
- **Epoch Limits**: Maximum 2-3 epochs per experiment to save time
- **Excluded Techniques**: Back-translation, spell correction, stacking ensemble, extensive grid search (too slow)
- **Included Techniques**: Fast augmentation (synonym/swap/delete), 2-3 architectures (PhoBERT, XLM-RoBERTa, mBERT), simple preprocessing variants, limited hyperparameter search, simple ensemble (voting)
- Tasks marked with `*` are optional and can be skipped for faster execution
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation and time tracking
- The implementation uses Python with PyTorch and Transformers library
- All experiments tracked using ExperimentTracker with time logging
- Focus on high-impact experiments that can complete within time budget
- Target performance: ≥75% accuracy on test set

## Time Breakdown Estimate

| Phase | Tasks | Estimated Time |
|-------|-------|----------------|
| Setup & Infrastructure | 1-3 | 35 min |
| Baseline Reproduction | 4-5 | 25 min |
| Data Augmentation | 6 | 35 min |
| Alternative Architectures | 7-8 | 50 min |
| Preprocessing Variants | 9 | 25 min |
| Hyperparameter Optimization | 10-11 | 40 min |
| Evaluation Framework | 12 | 10 min |
| Ensemble Methods | 13-14 | 20 min |
| Final Selection & Docs | 15-17 | 25 min |
| **Total** | | **~3.5-4 hours** |
