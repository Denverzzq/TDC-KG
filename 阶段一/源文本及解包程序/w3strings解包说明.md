根据社区对 REDengine 3 .w3strings 格式的逆向分析，如，GitHub 上的 hhrhhr/Lua-utils-for-Witcher-3、Witcher3StringEditor和 Nexus 里面对游戏开发的Mod

**RTSW 文件头二进制结构**

cn.w3strings是按固定二进制格式排布的：

前 4 字节（Magic Bytes）：固定为 "RTSW"（即 WSTR / Witcher Strings 的倒序），用于校验文件类型。

第 5–10 字节：4 字节版本号 version（决定编码：经典版 162/163 为 UTF-16LE，次世代版 164 为 UTF-8）+ 2 字节密钥高位 key_head。

中间三段数据块：用自定义的 bit6 变长整数（read_section_count）标明条数，依次存放 “字符串索引表 (sid, offset, length)” ，“KeyHash 映射表 (khash, kid)” 和 “连续拼接的字符串字节缓冲区”。

末尾 2 字节：存放密钥低位 key_tail。

**混淆结构**

CDPR 对 .w3strings 设计了一套基于语言的异或混淆机制：

拼密钥查表：把文件头的 key_head 和文件尾的 key_tail 拼成 32 位 full_key = (key_head << 16) | key_tail，查 CDPR 的语言映射表 LANGUAGES 得到对应的 magic 值（例如英文 0x79321793、简中 0x00000000 。简中可以算作没有）。

还原 ID：每条记录的真实 ID 需用 sid ^ magic 异或还原。

循环移位异或还原正文：取 key = (magic >> 8) & 0xFFFF，对字符串逐字节与 (length + 1) * key 做异或，每处理一个字符就把 16 位 key 循环左移 1 位 ((key << 1) | (key >> 15)) & 0xFFFF。

**简中解包流程**

读文件头：先读前 4 字节校验 RTSW，再读 4 字节版本号（实测为 164，确定采用 UTF-8，单位长度 unit = 1 字节）和 2 字节密钥高位。

读索引表（目录）：读出变长条目总数 97,835，接着按每条 12 字节把全部目录读进内存。每条目录包含 3 个整数：(sid, offset, length)，分别对应字符串 ID、在正文区的起始偏移、字节长度。

读 KeyHash 表并记下正文起点：依次读完 KeyHash 映射表和总字符单元数，把此时文件指针的位置记为正文缓冲区起点 buffer_start。

检查密钥：跳到文件末尾读最后 2 字节，与文件头 2 字节拼成密钥；简中包拼出 0x00000000，查表得 magic = 0，无需解密。

按偏移切片解码：遍历 97,835 条目录，每次将文件指针移到 buffer_start + offset，向后读取 length 个字节，直接按 UTF-8 解码为中文字符串。

按 ID 排序：把所有解码结果按 sid 升序排列，原本按块存放的同场景对话树便恢复了自然顺序。