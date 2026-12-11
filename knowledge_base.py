import os
from typing import List
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceBgeEmbeddings
from langchain_community.vectorstores import FAISS

# 配置国内 HuggingFace 镜像加速（防止国内云服务器拉模型超时）
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

# 1. 初始化小巧高效的中文向量模型（仅90MB，CPU毫秒级出结果）
EMBEDDING_MODEL_NAME = "BAAI/bge-small-zh-v1.5"
embeddings =  HuggingFaceBgeEmbeddings(
    model_name=EMBEDDING_MODEL_NAME,
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
)

VECTOR_STORE_DIR = "faiss_index"

def build_or_load_vector_db():
    """构建或加载本地 FAISS 向量知识库"""
    if os.path.exists(VECTOR_STORE_DIR):
        try:
            return FAISS.load_local(VECTOR_STORE_DIR, embeddings, allow_dangerous_deserialization=True)
        except Exception:
            pass

    print("📚 [知识库初始化] 正在读取 knowledge/ 目录并构建向量索引...")
    loader = DirectoryLoader("knowledge", glob="*.txt", loader_cls=TextLoader, loader_kwargs={"encoding": "utf-8"})
    docs = loader.load()

    # 文本切片器：每段 300 字，重叠 50 字保持上下文连贯
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=50)
    splits = text_splitter.split_documents(docs)

    # 用 FAISS 构建向量索引并持久化到本地磁盘
    vector_db = FAISS.from_documents(splits, embeddings)
    vector_db.save_local(VECTOR_STORE_DIR)
    print(f"✅ [知识库构建完成] 共索引了 {len(splits)} 个知识切片，已存入 {VECTOR_STORE_DIR} 目录")
    return vector_db

# 全局单例向量库
vector_db = build_or_load_vector_db()

def search_knowledge(query: str, top_k: int=2) -> str:
    """语义搜索接口：输入问题或目的地，返回最相关的独家秘籍""" """语义搜索接口：输入问题或目的地，返回最相关的独家秘籍"""
    try:
        results = vector_db.similarity_search(query, k=top_k)
        if not results:
            return ""
        content_list = [f"- 秘籍片段 {i+1}：\n{doc.page_content.strip()}" for i, doc in enumerate(results)]
        return "\n\n".join(content_list)
    except Exception as e:
        print(f"知识库检索异常:{e}")
        return ""


if __name__ == "__main__":
    print("\n🔍 测一下知识库语义搜索：搜【故宫美食】")
    tips = search_knowledge("小众")
    print(tips)