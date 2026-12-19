from app.models import Article
from app.schemas.api import ArticleOut, SummaryOut


def article_to_out(article: Article) -> ArticleOut:
    summary = None
    if article.summary:
        summary = SummaryOut.model_validate(article.summary)
    return ArticleOut.model_validate(article).model_copy(update={"summary": summary})
