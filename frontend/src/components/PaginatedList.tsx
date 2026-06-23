import { useState, useEffect, type ReactNode } from "react";

export function PaginatedList<T>({
  items,
  renderItem,
  pageSize = 5,
  emptyText = "暂无数据",
  listClassName = "item-list"
}: {
  items: T[];
  renderItem: (item: T) => ReactNode;
  pageSize?: number;
  emptyText?: string;
  listClassName?: string;
}) {
  const [page, setPage] = useState(1);
  const [pageInput, setPageInput] = useState("1");
  const totalPages = Math.max(1, Math.ceil(items.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const visibleItems = items.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  useEffect(() => {
    if (page > totalPages) {
      setPage(totalPages);
    }
    setPageInput(String(currentPage));
  }, [currentPage, page, totalPages]);

  function goToPage(targetPage: number) {
    const boundedPage = Math.min(Math.max(targetPage, 1), totalPages);
    setPage(boundedPage);
    setPageInput(String(boundedPage));
  }

  if (items.length === 0) {
    return <p className="empty-state">{emptyText}</p>;
  }
  return (
    <>
      <ul className={listClassName}>{visibleItems.map(renderItem)}</ul>
      {totalPages > 1 ? (
        <nav className="pagination" aria-label="列表分页">
          <button type="button" disabled={currentPage === 1} onClick={() => goToPage(currentPage - 1)}>上一页</button>
          <span>{`${currentPage} / ${totalPages}，共 ${items.length} 条`}</span>
          <div className="pagination-jump">
            <label>
              跳转页码
              <input
                type="number"
                min="1"
                max={totalPages}
                value={pageInput}
                onChange={(event) => setPageInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    goToPage(Number(pageInput) || 1);
                  }
                }}
              />
            </label>
            <button type="button" onClick={() => goToPage(Number(pageInput) || 1)}>跳转</button>
          </div>
          <button type="button" disabled={currentPage === totalPages} onClick={() => goToPage(currentPage + 1)}>下一页</button>
        </nav>
      ) : null}
    </>
  );
}
