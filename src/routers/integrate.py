from fastapi import APIRouter, HTTPException
from src.models.schemas import TodoistRequest, CalendarRequest, IntegrationResponse
from src.services.errors import QueueError

router = APIRouter()


@router.post("/integrate/todoist", response_model=IntegrationResponse)
async def send_to_todoist(request: TodoistRequest):
    """
    Send action items to Todoist.
    MVP: Mock connector — logs and returns success without real API call.
    """
    # Mock: log action items
    action_items = request.action_items
    
    if not action_items:
        return IntegrationResponse(
            success=True,
            message="No action items to send",
            external_ids=[],
        )
    
    # In MVP, just log what would be sent
    import logging
    logger = logging.getLogger(__name__)
    for item in action_items:
        logger.info(f"[MOCK TODOIST] Would create task: {item.description} for {item.assignee} (deadline: {item.deadline})")
    
    # Return mock external IDs
    external_ids = [f"todoist-mock-{i}" for i in range(len(action_items))]
    
    return IntegrationResponse(
        success=True,
        message=f"Mock: {len(action_items)} action item(s) would be sent to Todoist",
        external_ids=external_ids,
    )


@router.post("/integrate/calendar", response_model=IntegrationResponse)
async def send_to_calendar(request: CalendarRequest):
    """
    Send events to Google Calendar.
    MVP: Mock connector — logs and returns success without real API call.
    """
    events = request.events
    
    if not events:
        return IntegrationResponse(
            success=True,
            message="No events to send",
            external_ids=[],
        )
    
    # In MVP, just log what would be sent
    import logging
    logger = logging.getLogger(__name__)
    for event in events:
        logger.info(f"[MOCK CALENDAR] Would create event: {event.title} on {event.date} at {event.time}")
    
    external_ids = [f"calendar-mock-{i}" for i in range(len(events))]
    
    return IntegrationResponse(
        success=True,
        message=f"Mock: {len(events)} event(s) would be sent to Google Calendar",
        external_ids=external_ids,
    )
