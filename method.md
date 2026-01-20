# Method: Trajectory-Aware Dynamic Oracle Framework (TDO-V3.0)

## 1. Perception & State Abstraction Layer (感知与状态抽象层)

### 1.1 增强语义状态 (Augmented Semantic State)

我们将 GUI 交互建模为增强的部分可观测马尔可夫决策过程（Augmented POMDP）。核心状态定义如下：

$$
\sigma^+_t = \langle \phi(o_t), \mathcal{M}_{trace}, \mathcal{G}_{curr} \rangle
$$

**参数定义：**

* **$\phi(o_t)$**: 当前屏幕的语义抽象（包含 DOM 树、截图特征、UI 实体集合）。
* **$\mathcal{M}_{trace}$**: 历史轨迹记忆，包含过去 $k$ 步的状态快照和评估得分，用于计算轨迹势能。
* **$\mathcal{G}_{curr}$**: 当前正在执行的**功能性子目标 (Functional Sub-goal)** 及其关联的**约束集合 (Constraint Set)**。

---

## 2. Hierarchical Planning & Constraint Instantiation (分层规划与约束实例化)

### 2.1 动态子目标生成 (Dynamic Sub-goal Generation)

系统不再为每一步生成约束，而是引入**子目标生命周期**。仅在初始化或“重规划”信号触发时，生成新的功能性子目标 $G_{sub}$：

$$
G_{sub}, \mathcal{E}_{sub} \leftarrow \text{Planner}(\text{UserInstruction}, \mathcal{M}_{trace})
$$

### 2.2 约束实例化函数 (Constraint Instantiation Function)

将抽象的子目标转化为可计算的**判别器集合**，而非单纯的文本描述。这被称为“约束实例化”：

$$
\mathcal{E}_{sub} = \{ \lambda_{VLM}(s), \lambda_{Rule}(s) \}
$$

**参数定义：**

* **$G_{sub}$**: 当前阶段的功能性目标（例如：“在搜索框输入 'iPhone 15'”）。
* **$\mathcal{E}_{sub}$**: 针对该子目标的**验收标准集合**（即 Oracle 的输入）。
  * $\lambda_{VLM}$: 视觉约束判别器（如：检查输入框内是否有字符）。
  * $\lambda_{Rule}$: 规则约束判别器（如：DOM 属性 `value` 是否非空）。

> **优化核心**：$\mathcal{E}_{sub}$ 在子目标完成或失效前保持**锁定 (Locked)**，避免每一步重新生成导致的评估标准漂移。

---

## 3. Dual-Oracle Evaluation Layer (双重预言机评估层)

### 3.1 State Oracle (微观评估 - 状态级)

基于**当前锁定的约束集合** $\mathcal{E}_{sub}$ 对当前状态进行静态评分：

$$
\text{corr}_t = \text{Agg}_{\mathbf{w}} \big( \lambda_{VLM}(\sigma^+_t), \lambda_{Rule}(\sigma^+_t) \big) \in [0, 1]
$$

### 3.2 Trajectory Oracle (宏观评估 - 趋势级)

引入**轨迹势能函数 (Trajectory Potential Function)** $\Psi$，用于判断 Agent 在达成当前子目标 $G_{sub}$ 过程中的动态趋势：

$$
\Psi(\tau_{\le t}) = \underbrace{\frac{\sum_{i=0}^{k} w_i (\text{corr}_{t-i} - \text{corr}_{t-i-1})}{\Delta t}}_{\text{Progress Velocity}} - \lambda \cdot \text{Cost}
$$

**参数定义：**

* **Progress Velocity**: 正确性得分的一阶导数（加权平滑），表示“是否在接近目标”。
* **Cost**: 步骤消耗惩罚。

### 3.3 趋势模式分类 (Pattern Classification)

根据势能 $\Psi$ 将当前行为分类为四种模式：

$$
\text{pattern}_t = \begin{cases}
\text{Progress} & \text{if } \Psi > \epsilon \text{ (势能上升)} \\
\text{Stagnation} & \text{if } |\Psi| \le \epsilon \text{ (势能停滞)} \\
\text{Oscillation} & \text{if } \text{StateLoop}(\tau_{\le t}) \text{ (状态循环)} \\
\text{Regression} & \text{if } \Psi < -\epsilon \text{ (势能倒退)}
\end{cases}
$$

---

## 4. Adaptive Meta-Control Layer (自适应元控制层)

这是系统的核心大脑，根据轨迹模式 $\text{pattern}_t$ 动态决定**约束的生命周期**和**推理模式**。

### 4.1 状态机转移逻辑

$$
\pi_{meta}(\text{pattern}_t) \rightarrow (\text{Constraint Action}, \text{Compute Mode})
$$

#### **场景 A: 进展顺利 (Progress)**

* **诊断**: 当前子目标 $G_{sub}$ 正确，且动作有效。
* **Constraint Action**: **Lock (锁定)**。复用当前的 $\mathcal{E}_{sub}$，**不**重新生成约束。
* **Compute Mode**: **Fast Critic ($Q_\theta$)**。使用快速直觉模型生成动作，节省 Token。
* **说明**: “既然路走对了，就不要频繁更换目标和标准，全速前进。”

#### **场景 B: 陷入僵局 (Stagnation)**

* **诊断**: 动作无效，但子目标可能仍正确（例如：点击没反应，需要重试或换个方式点）。
* **Constraint Action**: **Lock (锁定)**。坚持当前的 $\mathcal{E}_{sub}$。
* **Compute Mode**: **Slow Reasoner ($V_{search}$)**。启动 MCTS 或 ToT 深度搜索，寻找能突破当前状态的复杂动作序列。
* **说明**: “目标没问题，是手段不够强。保持标准，加强推理。”

#### **场景 C: 迷失或循环 (Oscillation / Regression)**

* **诊断**: 当前子目标 $G_{sub}$ 不可达，或者生成的约束 $\mathcal{E}_{sub}$ 存在幻觉/错误。
* **Constraint Action**: **Regenerate (重构)**。触发 Fairy 的 **RGR 重规划机制**。
    1. 废弃当前 $G_{sub}$ 和 $\mathcal{E}_{sub}$。
    2. 调用 Planner 生成新的 $G'_{sub}$ 和 $\mathcal{E}'_{sub}$。
* **Compute Mode**: **Re-Planning**。
* **说明**: “路走错了，或者导航错了。立即停车，重新规划路线。”

---

## 5. Unified Execution Loop (统一执行闭环)

### 5.1 动作生成

Agent 接收来自 Oracle 的反馈，根据元控制层的指令执行：

$$
a_{t+1} \sim \begin{cases}
\text{Policy}(\sigma^+_t, G_{sub}) & \text{if Progress (Fast)} \\
\text{Search}(\sigma^+_t, \mathcal{E}_{sub}) & \text{if Stagnation (Slow)} \\
\text{Wait} & \text{if Regression (Re-planning)}
\end{cases}
$$

### 5.2 系统演化流

完整的单步处理流程：

1. **Perceive**: 获取屏幕 $o_t$，更新状态 $\sigma^+_t$。
2. **Evaluate**:
    * 如果是新子目标，生成 $\mathcal{E}_{sub}$。
    * 计算 $\text{corr}_t$ (State Oracle)。
    * 计算 $\Psi$ (Trajectory Oracle)。
    * 判定 $\text{pattern}_t$。
3. **Control**:
    * 若 **Progress/Stagnation** $\rightarrow$ 保持 $\mathcal{E}_{sub}$，输出动作。
    * 若 **Regression** $\rightarrow$ 丢弃 $\mathcal{E}_{sub}$，回退到 **Plan** 阶段。
4. **Act**: 执行 $a_{t+1}$，环境流转。
