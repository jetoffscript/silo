const photoReplay = {
  "start": {
    "day": 1,
    "time": "08:00",
    "heading": "一张原件，两个核对地点",
    "letters": [
      {
        "sender": "档案值班员",
        "time": "08:00",
        "text": "请带原件到上层档案室。冲印号簿不能外借，我能查背号。"
      },
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "我家留过一张相似的合影，今晚我只能在中层食堂看。请让我当面辨认。"
      }
    ],
    "image": "workshop",
    "actions": [
      [
        "archive",
        "安排在上层档案室"
      ],
      [
        "canteen",
        "安排在中层食堂"
      ]
    ]
  },
  "archive": {
    "day": 1,
    "time": "18:00",
    "heading": "核对桌送来了回执",
    "letters": [
      {
        "sender": "核对桌收件盘",
        "time": "18:00",
        "text": "上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-file",
        "将回执存入市长私档"
      ],
      [
        "archive-post",
        "在三层换班板公布这张回执"
      ]
    ]
  },
  "archive-file": {
    "day": 2,
    "time": "18:00",
    "heading": "回执留在市长私档。今天没有居民就回执来信。",
    "letters": [],
    "image": "archive",
    "actions": [
      [
        "archive",
        "回到昨晚，换一种处理"
      ],
      [
        "start",
        "回到早晨，重选地点"
      ]
    ]
  },
  "archive-post": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "16:00",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:00",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive",
        "回到昨晚，换一种处理"
      ],
      [
        "start",
        "回到早晨，重选地点"
      ]
    ]
  },
  "canteen": {
    "day": 1,
    "time": "18:00",
    "heading": "核对桌送来了回执",
    "letters": [
      {
        "sender": "核对桌收件盘",
        "time": "18:00",
        "text": "中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-file",
        "将回执存入市长私档"
      ],
      [
        "canteen-post",
        "在三层换班板公布这张回执"
      ]
    ]
  },
  "canteen-file": {
    "day": 2,
    "time": "18:00",
    "heading": "回执留在市长私档。今天没有居民就回执来信。",
    "letters": [],
    "image": "canteen",
    "actions": [
      [
        "canteen",
        "回到昨晚，换一种处理"
      ],
      [
        "start",
        "回到早晨，重选地点"
      ]
    ]
  },
  "canteen-post": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "16:00",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:00",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen",
        "回到昨晚，换一种处理"
      ],
      [
        "start",
        "回到早晨，重选地点"
      ]
    ]
  }
};
