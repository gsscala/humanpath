"""A recurrent network that reads a scroll notch by notch, as a second detector.

It sees every gap and direction, so it can find patterns that the summary features of
``timing.py`` miss.
"""

from __future__ import annotations

import numpy as np
import torch
from sklearn.model_selection import GroupKFold
from timing import FRAME, frames
from torch import nn

LENGTH = 60


def encode(recording, notches: int) -> np.ndarray:
    times, steps = frames(recording)
    times, steps = times[:LENGTH], steps[:LENGTH] * np.sign(notches)
    gaps = np.diff(times, prepend=times[0] - 1) * FRAME
    rows = np.zeros((LENGTH, 4), np.float32)
    count = len(times)
    rows[:count, 0] = np.log(gaps) + 2.8
    rows[:count, 1] = gaps < 1.5 * FRAME
    rows[:count, 2] = steps
    rows[:count, 3] = 1
    return rows


class _Detector(nn.Module):
    def __init__(self, inputs: int) -> None:
        super().__init__()
        self.local = nn.Conv1d(inputs, 48, 5, padding=2)
        self.reader = nn.GRU(48, 48, batch_first=True, bidirectional=True)
        self.drop = nn.Dropout(0.3)
        self.decide = nn.Linear(192, 1)

    def forward(self, rows):
        mask = rows[:, :, 3:4]
        local = torch.relu(self.local(rows.transpose(1, 2))).transpose(1, 2)
        states = self.reader(self.drop(local))[0] * mask
        mean = states.sum(1) / mask.sum(1)
        peak = (states - 9 * (1 - mask)).max(1).values
        return self.decide(self.drop(torch.cat([mean, peak], 1)))[:, 0]


def neural_scores(real, fake, notches, users, epochs: int = 12) -> np.ndarray:
    """Cross-validated probability of being real, for real and then fake recordings."""
    torch.manual_seed(0)
    pairs = zip([*real, *fake], [*notches, *notches])
    data = torch.tensor(np.array([encode(*pair) for pair in pairs]))
    label = torch.tensor(np.repeat([1.0, 0.0], len(real)), dtype=torch.float32)
    groups = np.concatenate([users, users])
    scores = np.zeros(len(data))
    folds = GroupKFold(5, shuffle=True, random_state=0)
    for train, test in folds.split(data, label, groups):
        model = _Detector(data.shape[2])
        steps = epochs * (len(train) // 64 + 1)
        optimizer = torch.optim.AdamW(model.parameters(), 3e-3, weight_decay=0.05)
        schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, 3e-3, steps)
        for _ in range(epochs):
            for batch in torch.randperm(len(train)).split(64):
                rows = torch.as_tensor(train)[batch]
                loss = nn.functional.binary_cross_entropy_with_logits(
                    model(data[rows]), label[rows]
                )
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                schedule.step()
        model.eval()
        with torch.no_grad():
            scores[test] = torch.sigmoid(model(data[torch.as_tensor(test)])).numpy()
    return scores
