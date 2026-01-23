# Oracle Driven GUI Agent

* * *

## 1. 感知层

### 1.1 增强语义状态

$$
\sigma^+_t = \langle \phi(o_t), \mathcal{M}_{trace}, \mathcal{G}_{curr} \rangle

$$

**参数定义：**

* **$\phi(o_t)$**: 当前屏幕的语义抽象（包含 DOM 树、截图特征）。
  
* **$M_{trace}$**: 执行当前子目标的历史轨迹记忆，包含过去 $k$ 步的步骤和评估得分，用于计算轨迹势能。
  
* **${G}_{curr}$**: 当前正在执行的子目标
  
* **$G_{global}$**: 全局子目标集合
  

* * *

## 2. 动态子目标规划

仅在初始化或“重规划”信号触发时，生成新的子目标$G_{sub}$

### 2.1 初始规划

t=0时，基于**task**和**截图**，生成${G}_{global}$（全局子目标集合）

## 2.2 重规划

执行时，如果“重规划”信号触发，会进行下面操作：

* 当前$G_{curr}$无法完成
  
* 需要先执行新的子目标
  
* 当前$G_{curr}$粒度太大，需拆分
  

可以利用**队列**来修订${G}_{global}$（全局子目标集合）

* * *

## 3. 基于约束的Oracle

将抽象的子目标转化为可计算的**判别器集合**，而非单纯的文本描述。即**约束实例化”**

$$
\mathcal{E}_{sub} = \{ \lambda | \lambda \in \{\lambda_{VLM}(s), \lambda_{Rule}(s) \} \}

$$

**参数定义：**

* **$G_{sub}$**: 当前阶段的功能性目标（例如：“在搜索框输入 'iPhone 15'”）。
  
* **$\mathcal{E}_{sub}$**: 针对该子目标的**约束集合**（作为 Oracle 的预期状态部分）。
  

  * $\lambda_{VLM}$: 视觉约束判别器（如：检查输入框内是否有字符）。

  * $\lambda_{Rule}$: 规则约束判别器（如：DOM 属性 `value` 是否非空）。

> $\mathcal{E}_{sub}$在子目标$G_{sub}$**完成或失效前保持**锁定**，避免每一步重新生成导致的评估标准漂移。

* * *

## 4. 基于Oracle的趋势评估

* * *

### 4.1 State(微观评估 - 状态级)

基于**当前锁定的约束集合** $\mathcal{E}_{sub}$ 对当前状态进行静态评分：

$$
\text{corr}_t = \text{Agg}_{\mathbf{w}} \big( \lambda(\sigma^+_t) \big) \in [0, 1]

$$

### 4.2 Trajectory(宏观评估 - 趋势级)

引入**轨迹势能函数 (Trajectory Potential Function)** $\Psi$，用于判断 Agent 在达成当前子目标 $G_{sub}$ 过程中的动态趋势：

$$
\Psi(\tau_{\le t}) = \underbrace{\frac{\sum_{i=0}^{k} w_i (\text{corr}_{t-i} - \text{corr}_{t-i-1})}{\Delta t}}_{\text{Progress Velocity}} - \lambda \cdot \text{Cost}

$$

**参数定义：**

* **Progress Velocity**: 正确性得分的一阶导数（加权平滑），表示“是否在接近目标”。
  
* **Cost**: 步骤消耗惩罚。
  

### 3.3 趋势模式分类 (Pattern Classification)

根据势能 $\Psi$ 和阈值(threshold)$\epsilon$，将当前行为分类为五种模式：

$$
\text{pattern}_t = \begin{cases}

\text{Progress} & \text{if } \Psi > \epsilon \text{ (势能上升)} \\

\text{Stagnation} & \text{if } |\Psi| \le \epsilon \text{ (势能停滞)} \\

\text{Oscillation} & \text{if } \text{StateLoop}(\tau_{\le t}) \text{ (状态循环)} \\

\text{Regression} & \text{if } \Psi < -\epsilon \text{ (势能倒退)} \\

\text{Completed} & \text{if } corr_t \approx 1
\end{cases}

$$

* * *

## 5. Adaptive Meta-Control Layer (自适应元控制层)

根据轨迹模式 $\text{pattern}_t$ 动态决定**约束的生命周期**和**推理模式**。

### 5.1 状态机转移逻辑

$$
\pi_{meta}(\text{pattern}_t) \rightarrow (\text{Constraint Action}, \text{Compute Mode})

$$

#### **场景 A: 进展顺利 (Progress)**

* **诊断**: 当前子目标 $G_{sub}$ 正确，且动作有效。
  
* **Constraint Action**: **Lock (锁定)**。复用当前的 $\mathcal{E}_{sub}$，**不**重新生成约束。
  
* **Compute Mode**: **快思考**。使用快速直觉模型生成动作，节省 Token。
  
* **说明**: “既然路走对了，就不要频繁更换目标和标准，全速前进。”
  

#### **场景 B: 陷入僵局 (Stagnation)**

* **诊断**: 动作无效，但子目标和约束可能仍正确（例如：点击没反应，需要重试或换个方式点）。
  
* **Constraint Action**: **Lock (锁定)**。坚持当前的 $\mathcal{E}_{sub}$。
  
* **Compute Mode**: **慢思考**。使用慢思考模型。
  
* **说明**: “目标没问题，是手段不够强。保持标准，加强推理。”
  

#### **场景 C: 迷失或循环 (Oscillation / Regression)**

* **诊断**: 当前子目标 $G_{sub}$ 不可达，或者生成的约束 $\mathcal{E}_{sub}$ 存在幻觉/错误。
  
* **Constraint Action**: **Regenerate (重构)**。触发**重规划机制**。
  

    1. 废弃当前 $G_{sub}$ 和 $\mathcal{E}_{sub}$。

    2. 调用 Planner 生成新的 $G'_{sub}$ 和 $\mathcal{E}'_{sub}$。

    3.先使用慢思考启动

* **Compute Mode**: **重规划**。
  
* **说明**: “路走错了，或者导航错了。立即停车，重新规划路线。”
  

#### **场景 D**: 子目标完成(compeleted)

* 诊断：当前$\mathcal{E}_{sub}$全部完成，说明子目标 $G_{sub}=G_{k}$完成
  
* 开始对下一个子目标$G_{sub}=G_{k+1}$生成约束$\mathcal{E}_{sub}$，清空记忆
  

## 6. 动作闭环

### 5.1 动作生成

Agent 接收来自 Oracle 的反馈，根据元控制层的指令执行：

$$
a_{t+1} \sim \begin{cases}\text{Fast}(\sigma^+_t, G_{sub}) & \text{if Progress (Fast)} \\\text{Slow}(\sigma^+_t, \mathcal{E}_{sub}) & \text{if Stagnation (Slow)} or 启动\\\text{Wait} & \text{if Regression (Re-planning)}\end{cases}

$$

### 5.2 慢启动