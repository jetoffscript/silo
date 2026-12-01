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
        "archive-booked",
        "安排在上层档案室"
      ],
      [
        "canteen-booked",
        "安排在中层食堂"
      ]
    ]
  },
  "archive-booked": {
    "day": 1,
    "time": "08:00",
    "heading": "今晚旧照片核对桌设在上层档案室。",
    "letters": [],
    "image": "archive",
    "actions": [
      [
        "archive-booked-invite",
        "一步"
      ],
      [
        "archive",
        "到交班"
      ],
      [
        "start",
        "重选地点"
      ]
    ]
  },
  "archive-booked-invite": {
    "day": 1,
    "time": "12:00",
    "heading": "核对邀请已寄出",
    "letters": [
      {
        "sender": "市长 → 季师傅",
        "time": "12:00",
        "text": "今晚在上层档案室核对旧照片。可带原件、描图或婉拒。"
      },
      {
        "sender": "市长 → 档案值班员",
        "time": "12:00",
        "text": "今晚在上层档案室核对旧照片。可带原件、描图或婉拒。"
      },
      {
        "sender": "市长 → 罗川",
        "time": "12:00",
        "text": "今晚在上层档案室核对旧照片。可带原件、描图或婉拒。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive",
        "一步"
      ],
      [
        "archive",
        "到交班"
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
        "archive-file-filed",
        "将回执存入市长私档"
      ],
      [
        "archive-post-filed",
        "在三层换班板公布这张回执"
      ]
    ]
  },
  "archive-file-filed": {
    "day": 1,
    "time": "18:00",
    "heading": "回执已存入私档",
    "letters": [],
    "image": "archive",
    "actions": [
      [
        "archive-file",
        "一步"
      ],
      [
        "archive-file",
        "到交班"
      ],
      [
        "archive",
        "回到核对桌"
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
        "archive-file-audit",
        "收班后旁听"
      ],
      [
        "archive",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "archive-file-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "季师傅 → 档案值班员",
        "time": "16:00",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-file",
        "回市长办公室"
      ],
      [
        "archive",
        "回到上一次抉择"
      ]
    ]
  },
  "archive-post-filed": {
    "day": 1,
    "time": "18:00",
    "heading": "回执已在三层张贴",
    "letters": [],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1",
        "一步"
      ],
      [
        "archive-post",
        "到交班"
      ],
      [
        "archive",
        "回到核对桌"
      ]
    ]
  },
  "archive-post-step-1": {
    "day": 2,
    "time": "10:15",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice",
        "在下层张贴“请留意回执缺了拍摄年月”"
      ],
      [
        "archive-post-step-2",
        "一步"
      ],
      [
        "archive-post",
        "到交班"
      ]
    ],
    "decision": "archive-post-step-1-notice"
  },
  "archive-post-step-1-notice": {
    "day": 2,
    "time": "10:15",
    "heading": "补充通告已张贴",
    "letters": [
      {
        "sender": "市长 → 下层换班板",
        "time": "10:15",
        "text": "请留意回执缺了拍摄年月"
      }
    ],
    "image": "workshop",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-1",
        "一步"
      ],
      [
        "archive-post-step-1-notice-end",
        "到交班"
      ],
      [
        "archive-post-step-1",
        "回到张贴前"
      ]
    ]
  },
  "archive-post-step-1-notice-end-step-1": {
    "day": 2,
    "time": "10:45",
    "heading": "换班板记录",
    "letters": [
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "读到市长署名的通告：“请留意回执缺了拍摄年月”"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-2",
        "一步"
      ],
      [
        "archive-post-step-1-notice-end",
        "到交班"
      ]
    ]
  },
  "archive-post-step-1-notice-end-step-2": {
    "day": 2,
    "time": "16:30",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-2-copy-c39",
        "寄回执副本给柏宁"
      ],
      [
        "archive-post-step-1-notice-end",
        "一步"
      ],
      [
        "archive-post-step-1-notice-end",
        "到交班"
      ]
    ],
    "decision": "archive-post-step-1-notice-end-step-2-copy-c39"
  },
  "archive-post-step-1-notice-end-step-2-copy-c39": {
    "day": 2,
    "time": "16:30",
    "heading": "回执副本已寄出",
    "letters": [
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-2-copy-c39-end-step-1",
        "一步"
      ],
      [
        "archive-post-step-1-notice-end-step-2-copy-c39-end",
        "到交班"
      ],
      [
        "archive-post-step-1-notice-end-step-2",
        "回到投信前"
      ]
    ]
  },
  "archive-post-step-1-notice-end-step-2-copy-c39-end-step-1": {
    "day": 2,
    "time": "16:45",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-2-copy-c39-end",
        "一步"
      ],
      [
        "archive-post-step-1-notice-end-step-2-copy-c39-end",
        "到交班"
      ]
    ]
  },
  "archive-post-step-1-notice-end-step-2-copy-c39-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-2-copy-c39-end-audit",
        "收班后旁听"
      ],
      [
        "archive-post-step-1-notice-end-step-2",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "archive-post-step-1-notice-end-step-2-copy-c39-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "市长 → 下层换班板",
        "time": "10:15",
        "text": "请留意回执缺了拍摄年月"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "读到市长署名的通告：“请留意回执缺了拍摄年月”"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "我仍打算向消息来源核实。我对照了回执和自己读到的补充通告，拍摄年月仍没有依据。"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "11:00",
        "text": "我读了回执和补充通告。你手里的材料能核到拍摄年月吗？查不到的话，你能确认哪一项？"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "拆开市长的回信，读了附页上的核对回执。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "18:00",
        "text": "我签下的是“核过原件背号 18-7，与本室冲印簿同批”。我手里的记录不能确认拍摄年月。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-step-2-copy-c39-end",
        "回市长办公室"
      ],
      [
        "archive-post-step-1-notice-end-step-2",
        "回到上一次抉择"
      ]
    ]
  },
  "archive-post-step-1-notice-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end-audit",
        "收班后旁听"
      ],
      [
        "archive-post-step-1",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "archive-post-step-1-notice-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "市长 → 下层换班板",
        "time": "10:15",
        "text": "请留意回执缺了拍摄年月"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "读到市长署名的通告：“请留意回执缺了拍摄年月”"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "我仍打算向消息来源核实。我对照了回执和自己读到的补充通告，拍摄年月仍没有依据。"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "11:00",
        "text": "我读了回执和补充通告。你手里的材料能核到拍摄年月吗？查不到的话，你能确认哪一项？"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "18:00",
        "text": "我签下的是“核过原件背号 18-7，与本室冲印簿同批”。我手里的记录不能确认拍摄年月。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-1-notice-end",
        "回市长办公室"
      ],
      [
        "archive-post-step-1",
        "回到上一次抉择"
      ]
    ]
  },
  "archive-post-step-2": {
    "day": 2,
    "time": "16:30",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36",
        "寄回执副本给柏宁"
      ],
      [
        "archive-post",
        "一步"
      ],
      [
        "archive-post",
        "到交班"
      ]
    ],
    "decision": "archive-post-step-2-copy-c36"
  },
  "archive-post-step-2-copy-c36": {
    "day": 2,
    "time": "16:30",
    "heading": "回执副本已寄出",
    "letters": [
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end-step-1",
        "一步"
      ],
      [
        "archive-post-step-2-copy-c36-end",
        "到交班"
      ],
      [
        "archive-post-step-2",
        "回到投信前"
      ]
    ]
  },
  "archive-post-step-2-copy-c36-end-step-1": {
    "day": 2,
    "time": "16:45",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end-step-1-notice",
        "在下层张贴“请留意回执缺了拍摄年月”"
      ],
      [
        "archive-post-step-2-copy-c36-end",
        "一步"
      ],
      [
        "archive-post-step-2-copy-c36-end",
        "到交班"
      ]
    ],
    "decision": "archive-post-step-2-copy-c36-end-step-1-notice"
  },
  "archive-post-step-2-copy-c36-end-step-1-notice": {
    "day": 2,
    "time": "16:45",
    "heading": "补充通告已张贴",
    "letters": [
      {
        "sender": "市长 → 下层换班板",
        "time": "16:45",
        "text": "请留意回执缺了拍摄年月"
      }
    ],
    "image": "workshop",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end-step-1-notice-end",
        "一步"
      ],
      [
        "archive-post-step-2-copy-c36-end-step-1-notice-end",
        "到交班"
      ],
      [
        "archive-post-step-2-copy-c36-end-step-1",
        "回到张贴前"
      ]
    ]
  },
  "archive-post-step-2-copy-c36-end-step-1-notice-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end-step-1-notice-end-audit",
        "收班后旁听"
      ],
      [
        "archive-post-step-2-copy-c36-end-step-1",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "archive-post-step-2-copy-c36-end-step-1-notice-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "向消息来源核实 → 照常值班。我读了公示原文。"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "拆开市长的回信，读了附页上的核对回执。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      },
      {
        "sender": "市长 → 下层换班板",
        "time": "16:45",
        "text": "请留意回执缺了拍摄年月"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end-step-1-notice-end",
        "回市长办公室"
      ],
      [
        "archive-post-step-2-copy-c36-end-step-1",
        "回到上一次抉择"
      ]
    ]
  },
  "archive-post-step-2-copy-c36-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end-audit",
        "收班后旁听"
      ],
      [
        "archive-post-step-2",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "archive-post-step-2-copy-c36-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "向消息来源核实 → 照常值班。我读了公示原文。"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "拆开市长的回信，读了附页上的核对回执。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-step-2-copy-c36-end",
        "回市长办公室"
      ],
      [
        "archive-post-step-2",
        "回到上一次抉择"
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
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post-audit",
        "收班后旁听"
      ],
      [
        "archive",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "archive-post-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "向消息来源核实 → 照常值班。我读了公示原文。"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。上层档案室核对回执：原件到桌。档案值班员：核过原件背号 18-7，与本室冲印簿同批。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "archive",
    "actions": [
      [
        "archive-post",
        "回市长办公室"
      ],
      [
        "archive",
        "回到上一次抉择"
      ]
    ]
  },
  "canteen-booked": {
    "day": 1,
    "time": "08:00",
    "heading": "今晚旧照片核对桌设在中层食堂。",
    "letters": [],
    "image": "canteen",
    "actions": [
      [
        "canteen-booked-invite",
        "一步"
      ],
      [
        "canteen",
        "到交班"
      ],
      [
        "start",
        "重选地点"
      ]
    ]
  },
  "canteen-booked-invite": {
    "day": 1,
    "time": "12:00",
    "heading": "核对邀请已寄出",
    "letters": [
      {
        "sender": "市长 → 季师傅",
        "time": "12:00",
        "text": "今晚在中层食堂核对旧照片。可带原件、描图或婉拒。"
      },
      {
        "sender": "市长 → 档案值班员",
        "time": "12:00",
        "text": "今晚在中层食堂核对旧照片。可带原件、描图或婉拒。"
      },
      {
        "sender": "市长 → 罗川",
        "time": "12:00",
        "text": "今晚在中层食堂核对旧照片。可带原件、描图或婉拒。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen",
        "一步"
      ],
      [
        "canteen",
        "到交班"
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
        "canteen-file-filed",
        "将回执存入市长私档"
      ],
      [
        "canteen-post-filed",
        "在三层换班板公布这张回执"
      ]
    ]
  },
  "canteen-file-filed": {
    "day": 1,
    "time": "18:00",
    "heading": "回执已存入私档",
    "letters": [],
    "image": "canteen",
    "actions": [
      [
        "canteen-file",
        "一步"
      ],
      [
        "canteen-file",
        "到交班"
      ],
      [
        "canteen",
        "回到核对桌"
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
        "canteen-file-audit",
        "收班后旁听"
      ],
      [
        "canteen",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "canteen-file-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "档案值班员 → 季师傅",
        "time": "15:15",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "季师傅 → 罗川",
        "time": "16:00",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      },
      {
        "sender": "罗川 → 季师傅",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-file",
        "回市长办公室"
      ],
      [
        "canteen",
        "回到上一次抉择"
      ]
    ]
  },
  "canteen-post-filed": {
    "day": 1,
    "time": "18:00",
    "heading": "回执已在三层张贴",
    "letters": [],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1",
        "一步"
      ],
      [
        "canteen-post",
        "到交班"
      ],
      [
        "canteen",
        "回到核对桌"
      ]
    ]
  },
  "canteen-post-step-1": {
    "day": 2,
    "time": "10:15",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice",
        "在下层张贴“请留意回执缺了拍摄年月”"
      ],
      [
        "canteen-post-step-2",
        "一步"
      ],
      [
        "canteen-post",
        "到交班"
      ]
    ],
    "decision": "canteen-post-step-1-notice"
  },
  "canteen-post-step-1-notice": {
    "day": 2,
    "time": "10:15",
    "heading": "补充通告已张贴",
    "letters": [
      {
        "sender": "市长 → 下层换班板",
        "time": "10:15",
        "text": "请留意回执缺了拍摄年月"
      }
    ],
    "image": "workshop",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-1",
        "一步"
      ],
      [
        "canteen-post-step-1-notice-end",
        "到交班"
      ],
      [
        "canteen-post-step-1",
        "回到张贴前"
      ]
    ]
  },
  "canteen-post-step-1-notice-end-step-1": {
    "day": 2,
    "time": "10:45",
    "heading": "换班板记录",
    "letters": [
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "读到市长署名的通告：“请留意回执缺了拍摄年月”"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-2",
        "一步"
      ],
      [
        "canteen-post-step-1-notice-end",
        "到交班"
      ]
    ]
  },
  "canteen-post-step-1-notice-end-step-2": {
    "day": 2,
    "time": "16:30",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40",
        "寄回执副本给柏宁"
      ],
      [
        "canteen-post-step-1-notice-end",
        "一步"
      ],
      [
        "canteen-post-step-1-notice-end",
        "到交班"
      ]
    ],
    "decision": "canteen-post-step-1-notice-end-step-2-copy-c40"
  },
  "canteen-post-step-1-notice-end-step-2-copy-c40": {
    "day": 2,
    "time": "16:30",
    "heading": "回执副本已寄出",
    "letters": [
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40-end-step-1",
        "一步"
      ],
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40-end",
        "到交班"
      ],
      [
        "canteen-post-step-1-notice-end-step-2",
        "回到投信前"
      ]
    ]
  },
  "canteen-post-step-1-notice-end-step-2-copy-c40-end-step-1": {
    "day": 2,
    "time": "16:45",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40-end",
        "一步"
      ],
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40-end",
        "到交班"
      ]
    ]
  },
  "canteen-post-step-1-notice-end-step-2-copy-c40-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40-end-audit",
        "收班后旁听"
      ],
      [
        "canteen-post-step-1-notice-end-step-2",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "canteen-post-step-1-notice-end-step-2-copy-c40-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "市长 → 下层换班板",
        "time": "10:15",
        "text": "请留意回执缺了拍摄年月"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "读到市长署名的通告：“请留意回执缺了拍摄年月”"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "我仍打算向消息来源核实。我对照了回执和自己读到的补充通告，拍摄年月仍没有依据。"
      },
      {
        "sender": "季师傅 → 罗川",
        "time": "11:00",
        "text": "我读了回执和补充通告。你手里的材料能核到拍摄年月吗？查不到的话，你能确认哪一项？"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "15:15",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "拆开市长的回信，读了附页上的核对回执。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      },
      {
        "sender": "罗川 → 季师傅",
        "time": "18:00",
        "text": "我签下的是“我认出左边是家中旧合影里的长辈；拍摄年月看不出”。我手里的记录不能确认拍摄年月。"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-step-2-copy-c40-end",
        "回市长办公室"
      ],
      [
        "canteen-post-step-1-notice-end-step-2",
        "回到上一次抉择"
      ]
    ]
  },
  "canteen-post-step-1-notice-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end-audit",
        "收班后旁听"
      ],
      [
        "canteen-post-step-1",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "canteen-post-step-1-notice-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "市长 → 下层换班板",
        "time": "10:15",
        "text": "请留意回执缺了拍摄年月"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "读到市长署名的通告：“请留意回执缺了拍摄年月”"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "我仍打算向消息来源核实。我对照了回执和自己读到的补充通告，拍摄年月仍没有依据。"
      },
      {
        "sender": "季师傅 → 罗川",
        "time": "11:00",
        "text": "我读了回执和补充通告。你手里的材料能核到拍摄年月吗？查不到的话，你能确认哪一项？"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "15:15",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "罗川 → 季师傅",
        "time": "18:00",
        "text": "我签下的是“我认出左边是家中旧合影里的长辈；拍摄年月看不出”。我手里的记录不能确认拍摄年月。"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-1-notice-end",
        "回市长办公室"
      ],
      [
        "canteen-post-step-1",
        "回到上一次抉择"
      ]
    ]
  },
  "canteen-post-step-2": {
    "day": 2,
    "time": "16:30",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37",
        "寄回执副本给柏宁"
      ],
      [
        "canteen-post",
        "一步"
      ],
      [
        "canteen-post",
        "到交班"
      ]
    ],
    "decision": "canteen-post-step-2-copy-c37"
  },
  "canteen-post-step-2-copy-c37": {
    "day": 2,
    "time": "16:30",
    "heading": "回执副本已寄出",
    "letters": [
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end-step-1",
        "一步"
      ],
      [
        "canteen-post-step-2-copy-c37-end",
        "到交班"
      ],
      [
        "canteen-post-step-2",
        "回到投信前"
      ]
    ]
  },
  "canteen-post-step-2-copy-c37-end-step-1": {
    "day": 2,
    "time": "16:45",
    "heading": "市长收到来信",
    "letters": [
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end-step-1-notice",
        "在下层张贴“请留意回执缺了拍摄年月”"
      ],
      [
        "canteen-post-step-2-copy-c37-end",
        "一步"
      ],
      [
        "canteen-post-step-2-copy-c37-end",
        "到交班"
      ]
    ],
    "decision": "canteen-post-step-2-copy-c37-end-step-1-notice"
  },
  "canteen-post-step-2-copy-c37-end-step-1-notice": {
    "day": 2,
    "time": "16:45",
    "heading": "补充通告已张贴",
    "letters": [
      {
        "sender": "市长 → 下层换班板",
        "time": "16:45",
        "text": "请留意回执缺了拍摄年月"
      }
    ],
    "image": "workshop",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end-step-1-notice-end",
        "一步"
      ],
      [
        "canteen-post-step-2-copy-c37-end-step-1-notice-end",
        "到交班"
      ],
      [
        "canteen-post-step-2-copy-c37-end-step-1",
        "回到张贴前"
      ]
    ]
  },
  "canteen-post-step-2-copy-c37-end-step-1-notice-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end-step-1-notice-end-audit",
        "收班后旁听"
      ],
      [
        "canteen-post-step-2-copy-c37-end-step-1",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "canteen-post-step-2-copy-c37-end-step-1-notice-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "向消息来源核实 → 照常值班。我读了公示原文。"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "15:15",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "拆开市长的回信，读了附页上的核对回执。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      },
      {
        "sender": "市长 → 下层换班板",
        "time": "16:45",
        "text": "请留意回执缺了拍摄年月"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end-step-1-notice-end",
        "回市长办公室"
      ],
      [
        "canteen-post-step-2-copy-c37-end-step-1",
        "回到上一次抉择"
      ]
    ]
  },
  "canteen-post-step-2-copy-c37-end": {
    "day": 2,
    "time": "18:00",
    "heading": "回执已张贴。今天来信的人：陈冬、柏宁。",
    "letters": [
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end-audit",
        "收班后旁听"
      ],
      [
        "canteen-post-step-2",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "canteen-post-step-2-copy-c37-end-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "向消息来源核实 → 照常值班。我读了公示原文。"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "15:15",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "市长 → 柏宁",
        "time": "16:30",
        "text": "随信寄来昨晚核对回执的副本。附页：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "拆开市长的回信，读了附页上的核对回执。"
      },
      {
        "sender": "柏宁",
        "time": "16:45",
        "text": "副本收到了，我能对照原文了。登记里没能确认拍摄年月，还有谁能为年月作证？"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-step-2-copy-c37-end",
        "回市长办公室"
      ],
      [
        "canteen-post-step-2",
        "回到上一次抉择"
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
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post-audit",
        "收班后旁听"
      ],
      [
        "canteen",
        "回到上一次抉择"
      ],
      [
        "start",
        "回到第一天早晨"
      ]
    ]
  },
  "canteen-post-audit": {
    "day": 2,
    "time": "18:00",
    "heading": "次日见闻",
    "letters": [
      {
        "sender": "罗川",
        "time": "08:00",
        "text": "在中层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "卢青",
        "time": "08:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈",
        "time": "09:15",
        "text": "在上层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾",
        "time": "09:30",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "苏牧",
        "time": "10:00",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "照常值班 → 向市长索取说明。我读了公示原文。"
      },
      {
        "sender": "陈冬",
        "time": "10:15",
        "text": "我读到这张公示了。照片的拍摄年月还有别的见证吗？我先不把它当成今天外面的证明。"
      },
      {
        "sender": "季师傅",
        "time": "10:45",
        "text": "在下层换班板读到回执：中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "季师傅",
        "time": "11:00",
        "text": "向消息来源核实 → 照常值班。我读了公示原文。"
      },
      {
        "sender": "苏牧 → 柏宁",
        "time": "12:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "吴禾 → 罗川",
        "time": "12:30",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "林澈 → 林禾",
        "time": "13:00",
        "text": "我亲眼读了换班板上的回执。中层食堂核对回执：原件到桌。罗川：我认出左边是家中旧合影里的长辈；拍摄年月看不出。"
      },
      {
        "sender": "档案值班员 → 季师傅",
        "time": "15:15",
        "text": "你说的旧照片那件事，是亲眼看的，还是听谁说的？方便把依据给我看看吗？"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "照常值班 → 向市长索取说明。我听苏牧讲过。"
      },
      {
        "sender": "柏宁",
        "time": "16:30",
        "text": "我听苏牧谈过旧照片。能让我看一眼核对记录吗？"
      },
      {
        "sender": "季师傅 → 档案值班员",
        "time": "18:00",
        "text": "我亲眼看过原件。树下有两个人，照片缺了日期角，背面有冲印号 18-7。"
      }
    ],
    "image": "canteen",
    "actions": [
      [
        "canteen-post",
        "回市长办公室"
      ],
      [
        "canteen",
        "回到上一次抉择"
      ]
    ]
  }
};
