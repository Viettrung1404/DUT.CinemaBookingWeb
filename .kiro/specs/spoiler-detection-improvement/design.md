# Design Document: Spoiler Detection Improvement

## Overview

This design document outlines the architecture and implementation strategy for improving the Vietnamese movie review spoiler detection system from its current 63% accuracy baseline to a target of 75-80% accuracy. The system will implement a comprehensive ML experimentation framework that systematically evaluates multiple improvement techniques including data augmentation, alternative model architectures, advanced preprocessing, hyperparameter optimization, and ensemble methods.

### Current State

- **Model**: PhoBERT (vinai/phobert-base-v2) fine-tuned for binary classification
- **Dataset**: 50K IMDB reviews translated from English to Vietnamese
- **Pipeline**: Translation → Preprocessing (underthesea tokenization + stopword removal) → Fine-tuning → Evaluation
- **Performance**: ~63% accuracy (insufficient for production)

### Design Goals

1. **Systematic Experimentation**: Implement a structured framework for testing multiple improvement techniques
2. **Reproducibility**: Ensure all experiments are tracked and reproducible
3. **Performance Target**: Achieve ≥75% accuracy on test set
4. **Comparison Framework**: Enable fair comparison across all model variants
5. **Best Model Selection**: Identify and validate the optimal configuration

### Key Design Principles

- **Modular Architecture**: Separate concerns (data, models, training, evaluation, tracking)
- **Experiment-Driven**: Every technique is an experiment with tracked metrics
- **Fair Comparison**: Use identical test sets and evaluation metrics across all experiments
- **Incremental Improvement**: Build on baseline, test one technique at a time
- **Production-Ready**: Selected model must be deployable and maintainable

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph Data Layer
        A[Raw Dataset] --> B[Data Loader]
        B --> C[Preprocessing Pipeline]
        C --> D[Augmentation Module]
    end
    
    subgraph Model Layer
        E[Model Factory]
        E --> F1[PhoBERT]
        E --> F2[XLM-RoBERTa]
        E --> F3[mBERT]
        E --> F4[ViT5]
        E --> F5[BARTpho]
    end
    
    subgraph Training Layer
        G[Training Pipeline]
        H[Hyperparameter Optimizer]
        G --> I[Model Trainer]
        H --> I
    end
    
    subgraph Evaluation Layer
        J[Evaluation Framework]
        J --> K[Metrics Calculator]
        J --> L[Comparison Engine]
    end
    
    subgraph Ensemble Layer
        M[Ensemble Predictor]
        M --> N[Voting Ensemble]
        M --> O[Weighted Ensemble]
        M --> P[Stacking Ensemble]
    end
    
    subgraph Tracking Layer
        Q[Experiment Tracker]
        Q --> R[Model Registry]
        Q --> S[Metrics Store]
        Q --> T[Report Generator]
    end
    
    D --> G
    E --> G
    I --> J
    I --> M
    J --> Q
    M --> J
```

### Component Responsibilities

**Data Layer**
- Load and manage the 50K Vietnamese review dataset
- Implement preprocessing variants (with/without stopwords, spell correction, etc.)
- Apply data augmentation techniques (back-translation, synonym replacement, etc.)
- Split data into train/val/test sets consistently

**Model Layer**
- Provide factory for instantiating different model architectures
- Support PhoBERT, XLM-RoBERTa, mBERT, ViT5, BARTpho
- Handle model-specific tokenization and configuration
- Manage model checkpoints and loading

**Training Layer**
- Orchestrate training process for all model variants
- Implement hyperparameter search strategies
- Handle training loops with early stopping and checkpointing
- Support distributed training if needed

**Evaluation Layer**
- Compute standard metrics (accuracy, precision, recall, F1)
- Generate confusion matrices and per-class metrics
- Compare models fairly using identical test sets
- Perform statistical significance testing

**Ensemble Layer**
- Combine predictions from multiple models
- Implement voting, weighted voting, and stacking strategies
- Select optimal ensemble configuration

**Tracking Layer**
- Log all experiment parameters and results
- Store model checkpoints with metadata
- Generate comparison reports and visualizations
- Enable experiment search and filtering

## Components and Interfaces

### 1. Data Loader

**Purpose**: Load and manage the Vietnamese review dataset

**Interface**:
```python
class DataLoader:
    def __init__(self, data_path: str, seed: int = 42):
        """Initialize data loader with dataset path and random seed."""
        
    def load_dataset(self) -> pd.DataFrame:
        """Load the full 50K review dataset."""
        
    def split_data(self, train_ratio: float = 0.8, val_ratio: float = 0.1) -> Tuple[Dataset, Dataset, Dataset]:
        """Split data into train/val/test sets with stratification."""
        
    def get_class_distribution(self) -> Dict[str, int]:
        """Return distribution of spoiler vs non-spoiler reviews."""
```

### 2. Preprocessing Pipeline

**Purpose**: Transform raw text into model-ready format

**Interface**:
```python
class PreprocessingPipeline:
    def __init__(self, config: PreprocessingConfig):
        """Initialize with preprocessing configuration."""
        
    def clean_text(self, text: str) -> str:
        """Remove URLs, HTML tags, special characters."""
        
    def tokenize(self, text: str, method: str = 'word') -> str:
        """Apply Vietnamese word tokenization using underthesea."""
        
    def remove_stopwords(self, text: str) -> str:
        """Remove Vietnamese stopwords if enabled."""
        
    def spell_correct(self, text: str) -> str:
        """Apply Vietnamese spell correction if enabled."""
        
    def handle_emojis(self, text: str) -> str:
        """Convert emojis to text descriptions if enabled."""
        
    def process(self, text: str) -> str:
        """Apply full preprocessing pipeline."""
        
    def process_batch(self, texts: List[str]) -> List[str]:
        """Process multiple texts efficiently."""
```

**Configuration**:
```python
@dataclass
class PreprocessingConfig:
    remove_stopwords: bool = True
    spell_correction: bool = False
    emoji_handling: bool = False
    preserve_entities: bool = False
    tokenization_method: str = 'word'  # 'word' or 'subword'
```

### 3. Data Augmentation Module

**Purpose**: Generate augmented training samples to increase dataset size and diversity

**Interface**:
```python
class DataAugmentationModule:
    def __init__(self, config: AugmentationConfig):
        """Initialize with augmentation configuration."""
        
    def back_translate(self, text: str, target_lang: str = 'en') -> str:
        """Augment via back-translation (VI→EN→VI)."""
        
    def synonym_replace(self, text: str, n: int = 3) -> str:
        """Replace n words with Vietnamese synonyms."""
        
    def random_insert(self, text: str, n: int = 2) -> str:
        """Insert n contextually relevant words."""
        
    def random_swap(self, text: str, n: int = 2) -> str:
        """Swap positions of n random word pairs."""
        
    def random_delete(self, text: str, p: float = 0.1) -> str:
        """Delete each word with probability p."""
        
    def augment(self, text: str, label: int, num_aug: int = 1) -> List[Tuple[str, int]]:
        """Generate num_aug augmented samples preserving label."""
        
    def augment_dataset(self, dataset: Dataset, augmentation_factor: float = 0.5) -> Dataset:
        """Augment entire dataset by specified factor."""
```

**Configuration**:
```python
@dataclass
class AugmentationConfig:
    back_translation: bool = True
    synonym_replacement: bool = True
    random_insertion: bool = True
    random_swap: bool = True
    random_deletion: bool = True
    augmentation_factor: float = 0.5  # Increase dataset by 50%
    preserve_label: bool = True
```

### 4. Model Factory

**Purpose**: Create and configure different model architectures

**Interface**:
```python
class ModelFactory:
    @staticmethod
    def create_model(architecture: str, num_labels: int = 2, config: Optional[ModelConfig] = None) -> nn.Module:
        """Create model instance for specified architecture."""
        
    @staticmethod
    def get_tokenizer(architecture: str) -> PreTrainedTokenizer:
        """Get appropriate tokenizer for architecture."""
        
    @staticmethod
    def get_supported_architectures() -> List[str]:
        """Return list of supported model architectures."""
```

**Supported Architectures**:
- `phobert`: vinai/phobert-base-v2
- `xlm-roberta`: xlm-roberta-base
- `mbert`: bert-base-multilingual-cased
- `vit5`: VietAI/vit5-base
- `bartpho`: vinai/bartpho-word (if available)

### 5. Training Pipeline

**Purpose**: Orchestrate model training with configurable hyperparameters

**Interface**:
```python
class TrainingPipeline:
    def __init__(self, config: TrainingConfig, experiment_tracker: ExperimentTracker):
        """Initialize training pipeline with configuration and tracker."""
        
    def train(self, model: nn.Module, train_dataset: Dataset, val_dataset: Dataset) -> TrainingResult:
        """Train model and return results."""
        
    def evaluate(self, model: nn.Module, test_dataset: Dataset) -> EvaluationMetrics:
        """Evaluate model on test set."""
        
    def save_checkpoint(self, model: nn.Module, path: str, metadata: Dict):
        """Save model checkpoint with metadata."""
        
    def load_checkpoint(self, path: str) -> nn.Module:
        """Load model from checkpoint."""
```

**Configuration**:
```python
@dataclass
class TrainingConfig:
    learning_rate: float = 2e-5
    batch_size: int = 16
    num_epochs: int = 5
    dropout_rate: float = 0.1
    weight_decay: float = 0.01
    warmup_steps: int = 500
    max_seq_length: int = 256
    early_stopping_patience: int = 3
    gradient_accumulation_steps: int = 1
    fp16: bool = True  # Mixed precision training
    seed: int = 42
```

### 6. Hyperparameter Optimizer

**Purpose**: Search for optimal hyperparameter configuration

**Interface**:
```python
class HyperparameterOptimizer:
    def __init__(self, search_space: Dict[str, List], strategy: str = 'grid'):
        """Initialize with search space and strategy (grid/random/bayesian)."""
        
    def optimize(self, model_factory: Callable, train_dataset: Dataset, val_dataset: Dataset, n_trials: int = 50) -> OptimizationResult:
        """Run hyperparameter search and return best configuration."""
        
    def get_search_space(self) -> Dict[str, List]:
        """Return the hyperparameter search space."""
```

**Search Space**:
```python
SEARCH_SPACE = {
    'learning_rate': [1e-6, 5e-6, 1e-5, 2e-5, 5e-5, 1e-4],
    'batch_size': [8, 16, 32, 64],
    'num_epochs': [3, 5, 10, 15],
    'dropout_rate': [0.1, 0.2, 0.3, 0.5],
    'weight_decay': [0.0, 0.01, 0.1],
    'warmup_steps': [0, 100, 500, 1000]
}
```

### 7. Evaluation Framework

**Purpose**: Compute metrics and compare model performance

**Interface**:
```python
class EvaluationFramework:
    def __init__(self, test_dataset: Dataset):
        """Initialize with test dataset."""
        
    def evaluate_model(self, model: nn.Module, model_name: str) -> EvaluationMetrics:
        """Evaluate single model and return metrics."""
        
    def compare_models(self, models: Dict[str, nn.Module]) -> ComparisonResult:
        """Compare multiple models and rank by performance."""
        
    def statistical_significance_test(self, model1_preds: np.ndarray, model2_preds: np.ndarray, labels: np.ndarray) -> float:
        """Perform McNemar's test for statistical significance."""
        
    def generate_confusion_matrix(self, predictions: np.ndarray, labels: np.ndarray) -> np.ndarray:
        """Generate confusion matrix."""
        
    def error_analysis(self, model: nn.Module, misclassified_samples: List[int]) -> ErrorAnalysisReport:
        """Analyze misclassified samples."""
```

**Metrics**:
```python
@dataclass
class EvaluationMetrics:
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    confusion_matrix: np.ndarray
    per_class_metrics: Dict[str, Dict[str, float]]
    inference_time: float
```

### 8. Ensemble Predictor

**Purpose**: Combine predictions from multiple models

**Interface**:
```python
class EnsemblePredictor:
    def __init__(self, models: List[nn.Module], strategy: str = 'voting'):
        """Initialize with list of models and ensemble strategy."""
        
    def predict(self, inputs: torch.Tensor) -> torch.Tensor:
        """Generate ensemble predictions."""
        
    def voting_ensemble(self, predictions: List[torch.Tensor]) -> torch.Tensor:
        """Majority voting across models."""
        
    def weighted_voting_ensemble(self, predictions: List[torch.Tensor], weights: List[float]) -> torch.Tensor:
        """Weighted voting based on validation performance."""
        
    def stacking_ensemble(self, predictions: List[torch.Tensor], meta_learner: nn.Module) -> torch.Tensor:
        """Stacking with meta-learner."""
        
    def optimize_weights(self, val_dataset: Dataset) -> List[float]:
        """Find optimal weights for weighted voting."""
```

### 9. Experiment Tracker

**Purpose**: Log experiments and enable reproducibility

**Interface**:
```python
class ExperimentTracker:
    def __init__(self, experiment_dir: str):
        """Initialize tracker with experiment directory."""
        
    def start_experiment(self, name: str, config: Dict) -> str:
        """Start new experiment and return experiment ID."""
        
    def log_params(self, experiment_id: str, params: Dict):
        """Log hyperparameters."""
        
    def log_metrics(self, experiment_id: str, metrics: Dict, step: Optional[int] = None):
        """Log metrics at specific step."""
        
    def log_artifact(self, experiment_id: str, artifact_path: str, artifact_type: str):
        """Log artifact (model checkpoint, plot, etc.)."""
        
    def end_experiment(self, experiment_id: str, status: str = 'completed'):
        """Mark experiment as completed."""
        
    def get_experiment(self, experiment_id: str) -> ExperimentRecord:
        """Retrieve experiment record."""
        
    def search_experiments(self, filters: Dict) -> List[ExperimentRecord]:
        """Search experiments by filters."""
        
    def generate_report(self, experiment_ids: List[str]) -> str:
        """Generate comparison report for experiments."""
```

### 10. Model Registry

**Purpose**: Store and manage model checkpoints

**Interface**:
```python
class ModelRegistry:
    def __init__(self, registry_dir: str):
        """Initialize registry with storage directory."""
        
    def register_model(self, model: nn.Module, name: str, metadata: Dict) -> str:
        """Register model and return model ID."""
        
    def load_model(self, model_id: str) -> Tuple[nn.Module, Dict]:
        """Load model and metadata by ID."""
        
    def list_models(self, filters: Optional[Dict] = None) -> List[ModelRecord]:
        """List registered models with optional filters."""
        
    def get_best_model(self, metric: str = 'accuracy') -> Tuple[nn.Module, Dict]:
        """Get best performing model by specified metric."""
        
    def delete_model(self, model_id: str):
        """Remove model from registry."""
```

## Data Models

### Dataset Schema

```python
@dataclass
class ReviewSample:
    """Single review sample."""
    review_id: str
    review_text: str  # Original English text
    vi_review_text: str  # Translated Vietnamese text
    processed_text: str  # Preprocessed text
    is_spoiler: bool
    label: int  # 0 or 1
    movie_id: str
    user_id: str
    rating: float
    review_date: str
```

### Experiment Record

```python
@dataclass
class ExperimentRecord:
    """Record of a single experiment."""
    experiment_id: str
    name: str
    timestamp: datetime
    status: str  # 'running', 'completed', 'failed'
    
    # Configuration
    model_architecture: str
    preprocessing_config: PreprocessingConfig
    augmentation_config: Optional[AugmentationConfig]
    training_config: TrainingConfig
    
    # Results
    metrics: EvaluationMetrics
    training_time: float
    model_checkpoint_path: str
    
    # Reproducibility
    random_seed: int
    git_commit: Optional[str]
    environment: Dict[str, str]
```

### Model Record

```python
@dataclass
class ModelRecord:
    """Record of a registered model."""
    model_id: str
    name: str
    architecture: str
    checkpoint_path: str
    
    # Performance
    accuracy: float
    f1_score: float
    precision: float
    recall: float
    
    # Metadata
    experiment_id: str
    training_date: datetime
    parameters_count: int
    model_size_mb: float
    
    # Configuration
    preprocessing_config: PreprocessingConfig
    training_config: TrainingConfig
```

### Comparison Result

```python
@dataclass
class ComparisonResult:
    """Result of comparing multiple models."""
    models: List[str]
    metrics_table: pd.DataFrame  # Rows=models, Cols=metrics
    rankings: Dict[str, List[str]]  # metric -> ranked model list
    best_model: str
    best_model_metrics: EvaluationMetrics
    statistical_tests: Dict[Tuple[str, str], float]  # (model1, model2) -> p-value
```

## Error Handling

### Error Categories

1. **Data Errors**
   - Missing or corrupted dataset files
   - Invalid data format
   - Insufficient data for splitting

2. **Model Errors**
   - Unsupported architecture
   - Model loading failures
   - Out of memory errors

3. **Training Errors**
   - Training divergence (NaN loss)
   - Checkpoint save failures
   - Early stopping triggered

4. **Evaluation Errors**
   - Metric computation failures
   - Invalid predictions
   - Test set mismatch

### Error Handling Strategy

```python
class SpoilerDetectionError(Exception):
    """Base exception for spoiler detection system."""
    pass

class DataError(SpoilerDetectionError):
    """Data loading or processing errors."""
    pass

class ModelError(SpoilerDetectionError):
    """Model creation or loading errors."""
    pass

class TrainingError(SpoilerDetectionError):
    """Training process errors."""
    pass

class EvaluationError(SpoilerDetectionError):
    """Evaluation errors."""
    pass
```

**Error Handling Principles**:
- Fail fast for configuration errors
- Retry with exponential backoff for transient errors (e.g., API calls for translation)
- Log all errors with full context
- Save partial results before failing
- Provide actionable error messages

### Logging Strategy

```python
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('spoiler_detection.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger('spoiler_detection')
```

**Log Levels**:
- `DEBUG`: Detailed information for debugging
- `INFO`: General information about experiment progress
- `WARNING`: Unexpected behavior that doesn't stop execution
- `ERROR`: Errors that cause experiment failure
- `CRITICAL`: System-level failures

## Testing Strategy

### Testing Approach

Since this is an ML experimentation project, property-based testing is not applicable. The testing strategy focuses on:

1. **Unit Tests**: Test individual components in isolation
2. **Integration Tests**: Test component interactions
3. **Evaluation Tests**: Validate metrics computation
4. **Regression Tests**: Ensure baseline performance is maintained

### Unit Tests

**Data Processing Tests**:
```python
def test_clean_text_removes_urls():
    """Test that URLs are removed from text."""
    
def test_clean_text_removes_html_tags():
    """Test that HTML tags are removed."""
    
def test_tokenize_vietnamese_word_level():
    """Test Vietnamese word tokenization."""
    
def test_remove_stopwords():
    """Test stopword removal."""
    
def test_augmentation_preserves_label():
    """Test that augmentation preserves original label."""
```

**Model Tests**:
```python
def test_model_factory_creates_phobert():
    """Test PhoBERT model creation."""
    
def test_model_factory_creates_xlm_roberta():
    """Test XLM-RoBERTa model creation."""
    
def test_model_forward_pass():
    """Test model forward pass with dummy input."""
    
def test_model_output_shape():
    """Test model output has correct shape."""
```

**Metrics Tests**:
```python
def test_accuracy_computation():
    """Test accuracy metric computation."""
    
def test_f1_score_computation():
    """Test F1 score computation."""
    
def test_confusion_matrix_generation():
    """Test confusion matrix generation."""
    
def test_per_class_metrics():
    """Test per-class precision/recall."""
```

### Integration Tests

```python
def test_end_to_end_training_pipeline():
    """Test complete training pipeline with small dataset."""
    
def test_preprocessing_to_model_integration():
    """Test that preprocessed data works with model."""
    
def test_augmentation_to_training_integration():
    """Test augmented data can be used for training."""
    
def test_ensemble_prediction_integration():
    """Test ensemble prediction with multiple models."""
```

### Evaluation Tests

```python
def test_baseline_reproduction():
    """Test that baseline model achieves ~63% accuracy."""
    
def test_evaluation_framework_consistency():
    """Test that evaluation produces consistent results."""
    
def test_comparison_ranking():
    """Test that model comparison ranks correctly."""
```

### Regression Tests

```python
def test_baseline_performance_maintained():
    """Ensure baseline performance doesn't degrade."""
    
def test_preprocessing_consistency():
    """Ensure preprocessing produces consistent output."""
```

### Test Configuration

```python
# pytest.ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
markers =
    unit: Unit tests
    integration: Integration tests
    slow: Slow tests (training)
    gpu: Tests requiring GPU
```

### Testing Best Practices

1. **Use Small Test Datasets**: Create fixtures with 100-1000 samples for fast tests
2. **Mock External Dependencies**: Mock translation APIs, model downloads
3. **Deterministic Tests**: Set random seeds for reproducibility
4. **GPU Tests**: Mark GPU-required tests separately
5. **Snapshot Testing**: Use snapshot tests for preprocessing output
6. **Performance Tests**: Track training time and memory usage

### Example Test Structure

```python
# tests/test_preprocessing.py
import pytest
from spoiler_detection.preprocessing import PreprocessingPipeline, PreprocessingConfig

@pytest.fixture
def sample_text():
    return "Đây là một bộ phim tuyệt vời! <br> http://example.com"

@pytest.fixture
def preprocessing_pipeline():
    config = PreprocessingConfig(remove_stopwords=True)
    return PreprocessingPipeline(config)

def test_clean_text_removes_urls(preprocessing_pipeline, sample_text):
    cleaned = preprocessing_pipeline.clean_text(sample_text)
    assert "http://example.com" not in cleaned
    
def test_clean_text_removes_html(preprocessing_pipeline, sample_text):
    cleaned = preprocessing_pipeline.clean_text(sample_text)
    assert "<br>" not in cleaned
```

### Continuous Integration

```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.9
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install pytest pytest-cov
      - name: Run unit tests
        run: pytest tests/ -m "unit" --cov=spoiler_detection
      - name: Run integration tests
        run: pytest tests/ -m "integration"
```

## Implementation Plan

### Phase 1: Infrastructure Setup (Week 1)

1. Set up project structure and dependencies
2. Implement DataLoader and PreprocessingPipeline
3. Implement ExperimentTracker and ModelRegistry
4. Create baseline reproduction script
5. Verify baseline achieves ~63% accuracy

### Phase 2: Data Augmentation (Week 2)

1. Implement DataAugmentationModule with all techniques
2. Run experiments with each augmentation technique individually
3. Run experiments with combined augmentation
4. Compare results against baseline

### Phase 3: Alternative Architectures (Week 3)

1. Implement ModelFactory with all architectures
2. Train each architecture with baseline preprocessing
3. Compare architectures on identical test set
4. Identify top-performing architectures

### Phase 4: Advanced Preprocessing (Week 4)

1. Implement preprocessing variants
2. Train models with each preprocessing variant
3. Compare preprocessing strategies
4. Identify optimal preprocessing configuration

### Phase 5: Hyperparameter Optimization (Week 5)

1. Implement HyperparameterOptimizer
2. Run hyperparameter search on top-performing architecture
3. Identify optimal hyperparameter configuration
4. Retrain with optimal configuration

### Phase 6: Ensemble Methods (Week 6)

1. Implement EnsemblePredictor
2. Create ensembles from top-performing models
3. Compare ensemble strategies
4. Evaluate ensemble performance

### Phase 7: Final Evaluation and Selection (Week 7)

1. Run comprehensive evaluation on all models
2. Perform statistical significance testing
3. Select best model (≥75% accuracy target)
4. Generate error analysis and recommendations
5. Create deployment documentation

### Phase 8: Documentation and Reporting (Week 8)

1. Generate experiment summary reports
2. Create performance comparison visualizations
3. Document best configuration and usage
4. Write deployment guide
5. Create README and setup instructions

## Deployment Considerations

### Model Serving

The selected best model will be deployed as a REST API:

```python
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class ReviewRequest(BaseModel):
    review_text: str

class PredictionResponse(BaseModel):
    is_spoiler: bool
    confidence: float

@app.post("/predict", response_model=PredictionResponse)
async def predict_spoiler(request: ReviewRequest):
    # Preprocess text
    processed_text = preprocessing_pipeline.process(request.review_text)
    
    # Tokenize
    inputs = tokenizer(processed_text, return_tensors="pt", max_length=256, truncation=True)
    
    # Predict
    with torch.no_grad():
        outputs = model(**inputs)
        probs = torch.softmax(outputs.logits, dim=-1)
        prediction = torch.argmax(probs, dim=-1).item()
        confidence = probs[0][prediction].item()
    
    return PredictionResponse(
        is_spoiler=bool(prediction),
        confidence=confidence
    )
```

### Performance Requirements

- **Latency**: < 200ms per prediction
- **Throughput**: > 100 requests/second
- **Availability**: 99.9% uptime
- **Model Size**: < 500MB for efficient loading

### Monitoring

- Track prediction latency and throughput
- Monitor model accuracy on production data
- Alert on accuracy degradation
- Log misclassifications for analysis

### Model Updates

- Retrain monthly with new data
- A/B test new models before full deployment
- Maintain model versioning
- Enable rollback to previous versions

