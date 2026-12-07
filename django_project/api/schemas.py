from pydantic import BaseModel


class FileMessage(BaseModel):
    rag_input_file_id: str
    file_url: str
    filename: str
    path: str
