# Smallville 的居民怎样从散步的念头走到花园

2023 年斯坦福与 Google 团队的 Smallville 有一个实际运行的游戏模拟器。作者画了地图和碰撞图，用 Phaser 显示小镇。服务器每个时间步同步 25 位居民的位置、动作和物件事件，再推进模拟时钟。每个人位于哪里，会改变他下一步能看到谁。[论文第 5 节](https://arxiv.org/html/2304.03442v2#S5) · [模拟循环](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/reverie.py#L336-L407)

论文里的 Eddy 打算在工作处附近散步。他知道林家、五金店、公园等地点。模型从 Eddy 知道的地点里先选林家，再逐层选到自家的花园。一个居民起初熟悉住所、工作地和常去的店，沿途看到的空间会加入自己的地点树。[论文第 5.1 节](https://arxiv.org/html/2304.03442v2#S5.SS1) · [逐层选址](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/persona/cognitive_modules/plan.py#L622-L631)

一个花园在地图上可以占很多格。公开代码把地址查成一组格子，最多随机取四格，优先保留眼下没有居民的格子。寻路从脚下沿上下左右逐层标记可通行的格子，再从终点沿距离递减的方向倒推出路线。程序比较候选路线的长度，保存选中的路线，每个模拟步最多走一格。若候选格全有人，代码会重新允许选择这些格子，因此两个人可能站在一起。[选格、比较路线与移动](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/persona/cognitive_modules/execute.py#L85-L153) · [四方向寻路](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/path_finder.py#L96-L170)

位置也参与社交。居民只从附近、与自己同一子区域的格子收集事件，并按距离取注意力容量允许的几条。看见熟人后，代码先检查两人是否睡觉、正在交谈或刚聊过，条件合适才询问模型要不要开口。同样，当居民还在路上、目的地址与对方相同时，程序可以请模型决定要不要等一等。[感知](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/persona/cognitive_modules/perceive.py#L70-L103) · [交谈和等待](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/persona/cognitive_modules/plan.py#L715-L779)

物件也能留下旁人可见的事件。例如店员做浓缩咖啡，模型生成咖啡机的状态描述。服务器在行走路径清空时把物件事件写到格子上，下一轮先清理旧事件。至于社会习惯，论文记录过居民在打烊后进店，也有人走进已被占用的单人浴室。地图规定走得进去，居民对营业时间和场所用途的理解仍可能出错。[物件状态的生成](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/persona/cognitive_modules/plan.py#L629-L652) · [物件事件的更新](https://github.com/joonspk-research/generative_agents/blob/fe05a71d3e4ed7d10bf68aa4eda6dd995ec070f4/reverie/backend_server/reverie.py#L328-L365) · [咖啡机示例](https://arxiv.org/html/2304.03442v2#S5) · [论文第 7.2 节](https://arxiv.org/html/2304.03442v2#S7.SS2)

地堡的泵房巡检已经用分钟表达类似的因果关系。居民从交接台出发要走三分钟，到时才抵达。开始核对后，留在现场满两分钟才签入巡检表，中途离场会中断。若要研究途中相遇，才需要把两端之间的走廊也表示出来。[路程](../../bunker/simulation/pump_round.py#L25) · [出发](../../bunker/simulation/pump_round.py#L265) · [抵达与签入](../../bunker/simulation/pump_round.py#L105)
