"""QLoRA fine-tune. Needs an NVIDIA GPU: pip install unsloth
Usage: python train.py train.jsonl v1"""
import signal, sys
from pathlib import Path
from unsloth import FastLanguageModel
from unsloth.chat_templates import train_on_responses_only
from datasets import load_dataset
from transformers import TrainerCallback
from trl import SFTConfig, SFTTrainer

data, version = sys.argv[1], sys.argv[2]
work = Path("runs") / version

model, tok = FastLanguageModel.from_pretrained(
    "unsloth/Qwen2.5-1.5B-Instruct", max_seq_length=2048, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=16, lora_dropout=0, random_state=7,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                    "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth")

ds = load_dataset("json", data_files=data, split="train").map(
    lambda r: {"text": tok.apply_chat_template(r["messages"],
                                               tokenize=False)},
    remove_columns=["messages"])

class StopOnSignal(TrainerCallback):
    stop = False
    def on_step_end(self, args, state, control, **kw):
        if self.stop:
            control.should_save = control.should_training_stop = True
        return control

stopper = StopOnSignal()
signal.signal(signal.SIGTERM, lambda *_: setattr(stopper, "stop", True))

trainer = SFTTrainer(
    model=model, tokenizer=tok, train_dataset=ds, callbacks=[stopper],
    args=SFTConfig(
        output_dir=str(work), dataset_text_field="text",
        per_device_train_batch_size=8, gradient_accumulation_steps=2,
        num_train_epochs=3, learning_rate=2e-4, warmup_steps=10,
        logging_steps=10, save_steps=50, save_total_limit=2,
        seed=7, report_to="none"))
# Grade the model on its answers only, not on repeating the prompt.
trainer = train_on_responses_only(
    trainer, instruction_part="<|im_start|>user\n",
    response_part="<|im_start|>assistant\n")

trainer.train(resume_from_checkpoint=any(work.glob("checkpoint-*")))
if stopper.stop:
    sys.exit(75)                 # interrupted; the next night resumes
model.save_pretrained_gguf(f"gguf-{version}", tok,
                           quantization_method="q8_0")
